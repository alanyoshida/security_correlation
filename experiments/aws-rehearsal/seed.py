"""Creates in Moto (simulated AWS) an account shaped like the synthetic scenario.

What it builds, in us-east-1 of the default Moto account:
  - an organization with an OU "producao" holding the account;
  - IAM user "ci-deploy" with an access key, allowed to assume "deploy-role";
  - role "api-checkout-role" (EC2 trust, instance profile) that reads the bucket
    "comprovantes-pagamentos", queries RDS and may assume "conciliacao-cross-role";
  - role "conciliacao-cross-role", which reads and writes the bucket "logs-centralizados";
  - an EC2 instance "api-checkout" with that instance profile and a private IP;
  - RDS instance "db-pagamentos", Lambda "etl-vendas", EKS cluster "eks-pagamentos",
    ECR repository "api-checkout" with one image;
  - the exposure to the internet (openspec/changes/exposure-adapters): an application load balancer
    "lb-api-checkout" with a listener on 443 and a security group open to 0.0.0.0/0, sending to the
    api-checkout instance; an instance "bastion-pagamentos" with a public IP and port 22 open; and the
    bucket "comprovantes-pagamentos" without the public access block.

Usage (Moto on 127.0.0.1:5000):
  .venv/bin/python seed.py
"""
import io
import json
import os
import zipfile

import boto3

ENDPOINT = os.environ.get("AWS_ENDPOINT_URL", "http://127.0.0.1:5000")
REGION = "us-east-1"
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")


def client(name):
    return boto3.client(name, region_name=REGION, endpoint_url=ENDPOINT)


def policy(statements):
    return json.dumps({"Version": "2012-10-17", "Statement": statements})


def trust(principal):
    return policy([{"Effect": "Allow", "Principal": principal, "Action": "sts:AssumeRole"}])


def main():
    account = client("sts").get_caller_identity()["Account"]
    org = client("organizations")
    org.create_organization(FeatureSet="ALL")
    root = org.list_roots()["Roots"][0]["Id"]
    ou = org.create_organizational_unit(ParentId=root, Name="producao")["OrganizationalUnit"]["Id"]
    org.move_account(AccountId=account, SourceParentId=root, DestinationParentId=ou)

    s3 = client("s3")
    for bucket in ("comprovantes-pagamentos", "logs-centralizados"):
        s3.create_bucket(Bucket=bucket)

    iam = client("iam")
    arn = lambda kind, name: f"arn:aws:{kind}:::{name}" if kind == "s3" else f"arn:aws:iam::{account}:{kind}/{name}"

    iam.create_role(RoleName="conciliacao-cross-role",
                    AssumeRolePolicyDocument=trust({"AWS": arn("role", "api-checkout-role")}))
    iam.put_role_policy(RoleName="conciliacao-cross-role", PolicyName="logs", PolicyDocument=policy([
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
         "Resource": [arn("s3", "logs-centralizados"), arn("s3", "logs-centralizados") + "/*"]}]))

    iam.create_role(RoleName="api-checkout-role", AssumeRolePolicyDocument=trust({"Service": "ec2.amazonaws.com"}))
    iam.put_role_policy(RoleName="api-checkout-role", PolicyName="app", PolicyDocument=policy([
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:ListBucket"],
         "Resource": [arn("s3", "comprovantes-pagamentos"), arn("s3", "comprovantes-pagamentos") + "/*"]},
        {"Effect": "Allow", "Action": ["rds-db:connect", "rds:DescribeDBInstances"], "Resource": "*"},
        {"Effect": "Allow", "Action": "sts:AssumeRole", "Resource": arn("role", "conciliacao-cross-role")}]))
    iam.create_instance_profile(InstanceProfileName="api-checkout-profile")
    iam.add_role_to_instance_profile(InstanceProfileName="api-checkout-profile", RoleName="api-checkout-role")

    iam.create_role(RoleName="deploy-role", AssumeRolePolicyDocument=trust({"AWS": arn("user", "ci-deploy")}))
    iam.put_role_policy(RoleName="deploy-role", PolicyName="deploy", PolicyDocument=policy([
        {"Effect": "Allow", "Action": ["s3:*"], "Resource": [arn("s3", "comprovantes-pagamentos") + "/*"]}]))
    iam.create_user(UserName="ci-deploy")
    iam.put_user_policy(UserName="ci-deploy", PolicyName="assume-deploy", PolicyDocument=policy([
        {"Effect": "Allow", "Action": "sts:AssumeRole", "Resource": arn("role", "deploy-role")}]))
    key = iam.create_access_key(UserName="ci-deploy")["AccessKey"]["AccessKeyId"]

    ec2 = client("ec2")
    vpc = ec2.create_vpc(CidrBlock="10.20.0.0/16")["Vpc"]["VpcId"]
    ec2.create_tags(Resources=[vpc], Tags=[{"Key": "Name", "Value": "vpc-pagamentos-prod"}])
    subnet = ec2.create_subnet(VpcId=vpc, CidrBlock="10.20.3.0/24")["Subnet"]["SubnetId"]
    image = ec2.describe_images(Owners=["amazon"])["Images"][0]["ImageId"]
    instance = ec2.run_instances(ImageId=image, MinCount=1, MaxCount=1, SubnetId=subnet, PrivateIpAddress="10.20.3.17",
                                 IamInstanceProfile={"Name": "api-checkout-profile"},
                                 TagSpecifications=[{"ResourceType": "instance",
                                                     "Tags": [{"Key": "Name", "Value": "api-checkout"}]}])
    instance_id = instance["Instances"][0]["InstanceId"]

    # Exposure: a second subnet (an ALB needs two zones), the open security groups, the load balancer and the bastion.
    subnet_b = ec2.create_subnet(VpcId=vpc, CidrBlock="10.20.4.0/24", AvailabilityZone=f"{REGION}b")["Subnet"]["SubnetId"]
    open_443 = ec2.create_security_group(GroupName="sg-checkout-443", Description="checkout 443 from the internet",
                                         VpcId=vpc)["GroupId"]
    ec2.authorize_security_group_ingress(GroupId=open_443, IpPermissions=[{
        "IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}])
    open_22 = ec2.create_security_group(GroupName="sg-bastion-22", Description="ssh from the internet",
                                        VpcId=vpc)["GroupId"]
    ec2.authorize_security_group_ingress(GroupId=open_22, IpPermissions=[{
        "IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}])
    elb = client("elbv2")
    lb = elb.create_load_balancer(Name="lb-api-checkout", Subnets=[subnet, subnet_b], SecurityGroups=[open_443],
                                  Scheme="internet-facing", Type="application")["LoadBalancers"][0]["LoadBalancerArn"]
    group = elb.create_target_group(Name="tg-api-checkout", Protocol="HTTPS", Port=443, VpcId=vpc,
                                    TargetType="instance")["TargetGroups"][0]["TargetGroupArn"]
    elb.register_targets(TargetGroupArn=group, Targets=[{"Id": instance_id}])
    elb.create_listener(LoadBalancerArn=lb, Protocol="HTTPS", Port=443,
                        DefaultActions=[{"Type": "forward", "TargetGroupArn": group}])
    bastion = ec2.run_instances(ImageId=image, MinCount=1, MaxCount=1, NetworkInterfaces=[{
        "DeviceIndex": 0, "SubnetId": subnet, "AssociatePublicIpAddress": True, "Groups": [open_22]}],
        TagSpecifications=[{"ResourceType": "instance", "Tags": [{"Key": "Name", "Value": "bastion-pagamentos"}]}])
    bastion_id = bastion["Instances"][0]["InstanceId"]
    s3.delete_public_access_block(Bucket="comprovantes-pagamentos")
    s3.put_bucket_acl(Bucket="comprovantes-pagamentos", ACL="public-read")

    client("rds").create_db_instance(DBInstanceIdentifier="db-pagamentos", DBInstanceClass="db.t3.micro",
                                     Engine="postgres", MasterUsername="app", MasterUserPassword="not-a-secret-123",
                                     AllocatedStorage=20, StorageEncrypted=False)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("handler.py", "def handler(event, context):\n    return {}\n")
    client("lambda").create_function(FunctionName="etl-vendas", Runtime="python3.12",
                                     Role=arn("role", "api-checkout-role"), Handler="handler.handler",
                                     Code={"ZipFile": buffer.getvalue()})

    client("eks").create_cluster(name="eks-pagamentos", roleArn=arn("role", "api-checkout-role"),
                                 resourcesVpcConfig={"subnetIds": [subnet]})
    ecr = client("ecr")
    ecr.create_repository(repositoryName="api-checkout")
    manifest = json.dumps({"schemaVersion": 2, "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                           "config": {"digest": "sha256:" + "a" * 64, "size": 1, "mediaType": "x"}, "layers": []})
    ecr.put_image(repositoryName="api-checkout", imageManifest=manifest, imageTag="1.8.2")

    print(json.dumps({"account": account, "ou": ou, "access_key": key, "instance": instance_id,
                      "vpc": vpc, "subnet": subnet, "load_balancer": lb, "bastion": bastion_id,
                      "security_groups": {"443": open_443, "22": open_22}}, indent=1))


if __name__ == "__main__":
    main()
