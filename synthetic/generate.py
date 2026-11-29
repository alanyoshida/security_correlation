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
    (AWS_ORG, "org-sintetica-aws", "organizacao", "aws", None, None, None),
    (AWS_OU_PROD, "ou-producao", "agrupador", "aws", "producao", AWS_ORG, None),
    (AWS_OU_NONPROD, "ou-nao-producao", "agrupador", "aws", "desenvolvimento", AWS_ORG, None),
    (aws_account("222222222201"), "pagamentos-prod", "escopo", "aws", "producao", AWS_OU_PROD, "222222222201"),
    (aws_account("222222222202"), "pagamentos-dev", "escopo", "aws", "desenvolvimento", AWS_OU_NONPROD, "222222222202"),
    (aws_account("222222222203"), "logistica-prod", "escopo", "aws", "producao", AWS_OU_PROD, "222222222203"),
    (aws_account("222222222204"), "plataforma-shared", "escopo", "aws", "producao", AWS_OU_PROD, "222222222204"),
    (aws_account("222222222205"), "sandbox-legado", "escopo", "aws", "desenvolvimento", AWS_ORG, "222222222205"),
    (GCP_ORG, "org-sintetica-gcp", "organizacao", "gcp", None, None, None),
    (GCP_DATA_FOLDER, "pasta-dados", "agrupador", "gcp", None, GCP_ORG, None),
    (gcp_project("synt-analytics-prod"), "synt-analytics-prod", "escopo", "gcp", "producao", GCP_DATA_FOLDER, "synt-analytics-prod"),
    (gcp_project("synt-ml-dev"), "synt-ml-dev", "escopo", "gcp", "desenvolvimento", GCP_DATA_FOLDER, "synt-ml-dev"),
    (gcp_project("synt-orfao"), "synt-orfao", "escopo", "gcp", "desenvolvimento", GCP_ORG, "synt-orfao"),
]

# scope -> [(type, name, cluster)]
RESOURCES = {
    "pagamentos-prod": [
        ("Cluster", "eks-pagamentos", None),
        ("Workload", "api-checkout", "eks-pagamentos"),
        ("Workload", "api-antifraude", "eks-pagamentos"),
        ("Workload", "worker-conciliacao", "eks-pagamentos"),
        ("Banco", "db-pagamentos", None),
        ("Bucket", "comprovantes-pagamentos", None),
        ("Funcao", "notifica-pagamento", None),
        ("MaquinaVirtual", "bastion-pagamentos", None),
    ],
    "pagamentos-dev": [
        ("Cluster", "eks-pagamentos-dev", None),
        ("Workload", "api-checkout", "eks-pagamentos-dev"),
        ("Banco", "db-pagamentos-dev", None),
    ],
    "logistica-prod": [
        ("MaquinaVirtual", "rastreio-01", None),
        ("MaquinaVirtual", "rastreio-02", None),
        ("Bucket", "etiquetas-logistica", None),
        ("Banco", "db-rotas", None),
    ],
    "plataforma-shared": [
        ("MaquinaVirtual", "api-gateway-compartilhado", None),
        ("MaquinaVirtual", "ci-runner-01", None),
        ("Bucket", "logs-centralizados", None),
    ],
    "sandbox-legado": [
        ("MaquinaVirtual", "teste-antigo-01", None),
        ("Bucket", "backup-2019", None),
    ],
    "synt-analytics-prod": [
        ("Cluster", "gke-analytics", None),
        ("Workload", "etl-vendas", "gke-analytics"),
        ("Bucket", "lake-vendas", None),
        ("Banco", "sql-relatorios", None),
    ],
    "synt-ml-dev": [
        ("MaquinaVirtual", "treino-gpu-01", None),
        ("Bucket", "datasets-ml", None),
    ],
    "synt-orfao": [
        ("MaquinaVirtual", "vm-esquecida", None),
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
        ("pagamentos-prod", "db-pagamentos", "escrita"),
        ("pagamentos-prod", "comprovantes-pagamentos", "leitura"),
    ],
    ("pagamentos-prod", "api-antifraude"): [("pagamentos-prod", "db-pagamentos", "leitura")],
    ("pagamentos-prod", "worker-conciliacao"): [
        ("pagamentos-prod", "db-pagamentos", "escrita"),
        ("pagamentos-prod", "comprovantes-pagamentos", "escrita"),
    ],
    ("synt-analytics-prod", "etl-vendas"): [
        ("synt-analytics-prod", "lake-vendas", "escrita"),
        ("synt-analytics-prod", "sql-relatorios", "escrita"),
    ],
}

# BU spreadsheet, with the columns `tipo_alvo, escopo, nome, bu, dono, atualizado_em`
SPREADSHEET = [
    ("escopo", "pagamentos-prod", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("escopo", "pagamentos-dev", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("escopo", "logistica-prod", "", "Logística", "time-logistica@exemplo.test", "2026-05-02"),
    ("escopo", "synt-analytics-prod", "", "Dados", "time-dados@exemplo.test", "2026-09-15"),
    ("agrupador", "pasta-dados", "", "Dados", "", "2026-09-15"),
    ("agrupador", "ou-producao", "", "Plataforma", "time-plataforma@exemplo.test", "2025-11-30"),
    ("organizacao", "org-sintetica-aws", "", "Corporativo", "seguranca@exemplo.test", "2025-01-15"),
    ("recurso", "plataforma-shared", "api-gateway-compartilhado", "Pagamentos", "time-pagamentos@exemplo.test", "2026-10-01"),
    # Planted defects: a name that no longer exists and an unknown scope.
    ("recurso", "pagamentos-prod", "api-checkout-v1", "Pagamentos", "time-pagamentos@exemplo.test", "2024-03-20"),
    ("escopo", "marketing-prod", "", "Marketing", "time-marketing@exemplo.test", "2025-06-11"),
]

SCENARIO_IP = "10.20.3.17"
SCENARIO_TIME = "2026-11-20T03:12:00Z"

SEVERITIES = ["critical", "high", "medium", "low"]
TITLES = {
    "AchadoDeCodigo": [
        "Dependência com negação de serviço",
        "Dependência desatualizada com falha de validação",
        "Injeção de SQL em consulta montada por concatenação",
        "Segredo fixo no código",
        "Desserialização insegura",
    ],
    "AchadoDePostura": [
        "Registro de acesso desativado",
        "Recurso sem criptografia em repouso",
        "Regra de rede aberta para qualquer origem",
        "Versionamento desativado",
    ],
    "VulnDeInfra": [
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
        self.nodes[id_] = {"id": id_, "tipo": type_, "props": {**props, "sintetico": True}}
        return id_

    def edge(self, from_id, rel, to_id, **props):
        base = {"fonte": "sintetico", "desde": START, "ate": None}
        self.edges.append({"de": from_id, "rel": rel, "para": to_id, "props": {**base, **props}})


def resource_id(cloud, ref, type_, name, cluster_id=None):
    """Native ID of the provider. A Kubernetes workload has none; it is composed with the cluster's."""
    if type_ == "Workload":
        return f"{cluster_id}/namespaces/apps/deployments/{name}"
    if cloud == "aws":
        region = "sa-east-1"
        if type_ == "Cluster":
            return f"arn:aws:eks:{region}:{ref}:cluster/{name}"
        if type_ == "Banco":
            return f"arn:aws:rds:{region}:{ref}:db:{name}"
        if type_ == "Bucket":
            return f"arn:aws:s3:::{name}"
        if type_ == "Funcao":
            return f"arn:aws:lambda:{region}:{ref}:function:{name}"
        if type_ == "MaquinaVirtual":
            suffix = hashlib.sha1(f"{ref}/{name}".encode()).hexdigest()[:17]
            return f"arn:aws:ec2:{region}:{ref}:instance/i-{suffix}"
    if cloud == "gcp":
        if type_ == "Cluster":
            return f"//container.googleapis.com/projects/{ref}/locations/southamerica-east1/clusters/{name}"
        if type_ == "Banco":
            return f"//sqladmin.googleapis.com/projects/{ref}/instances/{name}"
        if type_ == "Bucket":
            return f"//storage.googleapis.com/{name}"
        if type_ == "MaquinaVirtual":
            return f"//compute.googleapis.com/projects/{ref}/zones/southamerica-east1-a/instances/{name}"
    raise ValueError(f"no id rule for {cloud}/{type_}")


def address(g, network, ip):
    """Network address. The same private IP in another network is another address."""
    id_ = f"{network}/{ip}"
    if id_ not in g.nodes:
        g.node("EnderecoRede", id_, valor=ip, rede=network)
    return id_


def identity_id(cloud, ref, name):
    if cloud == "aws":
        return f"arn:aws:iam::{ref}:role/{name}-role"
    return f"//iam.googleapis.com/projects/{ref}/serviceAccounts/{name}@{ref}.iam.gserviceaccount.com"


def build_graph(rng):
    g = Graph()
    scopes = {}
    for id_, name, level, cloud, environment, parent, ref in SCOPES:
        g.node("Escopo", id_, nome=name, nivel=level, cloud_provider=cloud, ambiente=environment)
        scopes[name] = {"id": id_, "cloud": cloud, "ref": ref, "ambiente": environment}
        if parent:
            g.edge(id_, "FILHO_DE", parent)

    resources = {}  # (scope, name) -> id
    identities = {}
    for position, (scope, entries) in enumerate(RESOURCES.items()):
        e = scopes[scope]
        clusters = {}
        machine = 0
        for type_, name, cluster in entries:
            rid = resource_id(e["cloud"], e["ref"], type_, name, clusters.get(cluster))
            g.node(type_, rid, nome=name, cloud_provider=e["cloud"], ambiente=e["ambiente"], escopo_nome=scope)
            g.edge(rid, "ESTA_EM", e["id"])
            resources[(scope, name)] = rid
            if type_ == "Cluster":
                clusters[name] = rid
            if type_ == "Workload":
                g.edge(rid, "RODA_EM", clusters[cluster])
            if type_ in ("Workload", "Funcao", "MaquinaVirtual"):
                iid = identity_id(e["cloud"], e["ref"], name)
                g.node("IdentidadeDeWorkload", iid, nome=f"{name}-role" if e["cloud"] == "aws" else name,
                     cloud_provider=e["cloud"])
                g.edge(iid, "ESTA_EM", e["id"])
                # USA_IDENTIDADE does not go into the graph directly: it comes from the compute
                # inventory, a raw source read through an adapter (see raw_sources).
                identities[(scope, name)] = iid
            if type_ == "MaquinaVirtual":
                machine += 1
                # Every network uses the same range for machines, and some IPs repeat across
                # networks: the IP alone does not identify the VM.
                ip = address(g, f"vpc-{scope}", f"10.20.1.{10 + position + machine}")
                g.edge(rid, "TEM_ENDERECO", ip)

    # Accesses: the planted ones and, for the rest, one or two data resources of the same scope.
    for (scope, name), iid in identities.items():
        plan = ACCESSES.get((scope, name))
        if plan is None:
            data_resources = [n for t, n, _ in RESOURCES[scope] if t in ("Banco", "Bucket")]
            chosen = rng.sample(data_resources, k=min(len(data_resources), rng.randint(1, 2)))
            plan = [(scope, n, rng.choice(["leitura", "escrita"])) for n in chosen]
        for target_scope, target_name, level in plan:
            g.edge(iid, "ACESSA", resources[(target_scope, target_name)], nivel=level)

    # Assumable identity that crosses accounts: api-checkout -> conciliacao-cross -> central logs.
    cross = identity_id("aws", "222222222201", "conciliacao-cross")
    g.node("IdentidadeDeWorkload", cross, nome="conciliacao-cross-role", cloud_provider="aws")
    g.edge(cross, "ESTA_EM", scopes["pagamentos-prod"]["id"])
    g.edge(identities[("pagamentos-prod", "api-checkout")], "PODE_ASSUMIR", cross)
    g.edge(cross, "ACESSA", resources[("plataforma-shared", "logs-centralizados")], nivel="leitura")

    # People and access keys (for the T1078.004 scenario of stage 2).
    for scope, person, key, target in [
        ("pagamentos-prod", "ana.exemplo", "AKIASYNTEXEMPLO00001", "comprovantes-pagamentos"),
        ("logistica-prod", "bruno.exemplo", "AKIASYNTEXEMPLO00002", "etiquetas-logistica"),
    ]:
        e = scopes[scope]
        uid = f"arn:aws:iam::{e['ref']}:user/{person}"
        g.node("IdentidadeHumana", uid, nome=person, cloud_provider="aws")
        g.edge(uid, "ESTA_EM", e["id"])
        g.node("Credencial", key, nome=key, tipo_credencial="chave_de_acesso")
        g.edge(key, "AUTENTICA_COMO", uid)
        g.edge(uid, "ACESSA", resources[(scope, target)], nivel="leitura")

    # Images and repositories.
    images, repos = {}, {}
    for (scope, name), (repo, tag) in IMAGES.items():
        base = repo or name
        digest = "sha256:" + hashlib.sha256(f"{base}:{tag}".encode()).hexdigest()
        g.node("Imagem", digest, nome=f"registro.exemplo.test/{base}", tag=tag, digest=digest)
        g.edge(resources[(scope, name)], "EXECUTA", digest)
        images[(scope, name)] = digest
        if repo:
            url = f"{ORG_GITHUB}/{repo}"
            if repo not in repos:
                repos[repo] = g.node("Repo", url, nome=repo, url=url)
            g.edge(digest, "CONSTRUIDA_DE", url, fonte="sintetico:labels_oci")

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
                g.edge(resources[(scope, name)], "TEM_ENDERECO", ip,
                         pod=f"{name}-{suffix}", desde=iso(t), ate=iso(end) if end < window_end else None)
                t = end

    # The scenario IP, reassigned three times in the same network and repeated in another cloud.
    for scope, name, pod, since, until in [
        ("pagamentos-prod", "worker-conciliacao", "worker-conciliacao-5d7b9", "2026-11-18T06:00:00Z", "2026-11-19T22:10:00Z"),
        ("pagamentos-prod", "api-checkout", "api-checkout-7c9f8-x2k4q", "2026-11-19T22:15:00Z", "2026-11-20T09:40:00Z"),
        ("pagamentos-prod", "api-antifraude", "api-antifraude-6b8d4-p9w2z", "2026-11-20T09:45:00Z", None),
        ("synt-analytics-prod", "etl-vendas", "etl-vendas-84c6f-m3n7t", "2026-11-19T20:00:00Z", "2026-11-20T12:00:00Z"),
    ]:
        g.edge(resources[(scope, name)], "TEM_ENDERECO", address(g, f"vpc-{scope}", SCENARIO_IP),
                 pod=pod, desde=since, ate=until)

    return g, scopes, resources, identities, images, repos


def build_facts(rng, g, scopes, resources, images, repos):
    findings, counter = [], [0]

    def finding(type_, source, target_id, title, severity, cve=None, state="aberto", days_ago=30, **extra):
        counter[0] += 1
        target = g.nodes[target_id]
        doc = {
            "@timestamp": iso(REF - timedelta(days=days_ago)),
            "event": {"dataset": f"sintetico.{source}"},
            "titulo": title,
            "vulnerability": {"severity": severity, **({"id": cve} if cve else {})},
            "contexto": {
                "id": f"ACH-SYNT-{counter[0]:05d}",
                "tipo": type_,
                "estado": state,
                "alvo": {"id": target_id, "tipo": target["tipo"], "nome": target["props"].get("nome")},
                "sintetico": True,
                **extra,
            },
        }
        if "cloud_provider" in target["props"] and "escopo_nome" in target["props"]:
            e = scopes[target["props"]["escopo_nome"]]
            doc["cloud"] = {"provider": e["cloud"], "account": {"id": e["ref"]}}
        findings.append(doc)
        return doc["contexto"]["id"]

    checkout = resources[("pagamentos-prod", "api-checkout")]
    # Planted: the story of the scenario.
    finding("AchadoDeCodigo", "snyk", repos["api-checkout"], "Dependência com execução remota de código",
           "critical", cve="CVE-0000-10001", days_ago=12, exploit_publico=True, corrigido_na_versao="1.9.0")
    finding("AchadoDeCodigo", "snyk", repos["api-checkout"], "Registro de dados sensíveis em log", "medium", days_ago=60)
    finding("VulnDeInfra", "tenable_vm", images[("pagamentos-prod", "api-checkout")],
           "Imagem base com biblioteca de TLS vulnerável", "high", cve="CVE-0000-10002", days_ago=25)
    finding("AchadoDePostura", "tenable_cs", checkout, "Workload executa como root", "medium", days_ago=90)
    finding("AchadoDePostura", "tenable_cs", resources[("pagamentos-prod", "db-pagamentos")],
           "Banco sem criptografia em repouso", "high", days_ago=120)
    finding("AchadoDePostura", "tenable_cs", resources[("pagamentos-prod", "comprovantes-pagamentos")],
           "Bucket sem bloqueio de acesso público", "critical", days_ago=45)
    finding("AchadoDePostura", "tenable_cs", resources[("plataforma-shared", "logs-centralizados")],
           "Bucket de logs sem retenção definida", "low", days_ago=200)
    finding("AchadoDePostura", "tenable_cs", checkout, "Limite de recursos não definido", "low",
           state="corrigido", days_ago=150)

    # Background noise.
    sources = {"AchadoDeCodigo": "snyk", "AchadoDePostura": "tenable_cs", "VulnDeInfra": "tenable_vm"}
    targets = {
        "AchadoDeCodigo": sorted(repos.values()),
        "AchadoDePostura": sorted(resources.values()),
        "VulnDeInfra": sorted(set(images.values()))
        + sorted(i for i, n in g.nodes.items() if n["tipo"] == "MaquinaVirtual"),
    }
    for _ in range(160):
        type_ = rng.choice(list(sources))
        finding(type_, sources[type_], rng.choice(targets[type_]), rng.choice(TITLES[type_]),
               rng.choices(SEVERITIES, weights=[1, 3, 5, 4])[0],
               cve=f"CVE-0000-{rng.randint(20000, 29999)}" if type_ != "AchadoDePostura" else None,
               state=rng.choices(["aberto", "corrigido"], weights=[3, 1])[0], days_ago=rng.randint(1, 300))

    def incident(n, title, description, technique, targets_, days_ago, resolution):
        return {
            "@timestamp": iso(REF - timedelta(days=days_ago)),
            "titulo": title, "descricao": description, "tecnica": technique, "resolucao": resolution,
            "encerrado_em": iso(REF - timedelta(days=days_ago - 2)),
            "contexto": {"id": f"INC-SYNT-{n:04d}", "tipo": "Incidente",
                         "alvo": {"id": targets_}, "sintetico": True},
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
            "titulo": title, "descricao": description, "severidade": severity,
            "contexto": {"id": f"RSK-SYNT-{n:04d}", "tipo": "Risco",
                         "alvo": {"id": [bu_id(bu)]}, "sintetico": True},
        }

    risks = [
        risk(1, "Exposição de dados de cartão por falha em API pública",
              "As APIs de pagamento processam dados de cartão e estão expostas à internet.", "alto", "Pagamentos"),
        risk(2, "Indisponibilidade do checkout em datas de pico",
              "Dependência de um único cluster para o fluxo de compra.", "medio", "Pagamentos"),
        risk(3, "Vazamento de endereços de clientes", "Etiquetas contêm dados pessoais.", "alto", "Logística"),
        risk(4, "Uso de dados de produção em treino de modelos",
              "Conjuntos de dados copiados para ambiente de desenvolvimento.", "medio", "Dados"),
        risk(5, "Recursos sem responsável definido", "Contas antigas sem dono mapeado.", "medio", "Corporativo"),
    ]
    return findings, incidents, risks


def raw_sources(rng, g, identities, resources, findings):
    """The data in the native format of each source, as it arrives through the integrations.

    snyk, tenable_vm and tenable_cs are the findings written the way each vendor
    writes them; the adapters in ontology/adapters/ bring them back to the
    canonical model. inventario_computacao carries the identity of each compute.
    fonte_x is a new source, without an adapter, that the discovery must understand.
    """
    vm_ip = {a["de"]: g.nodes[a["para"]]["props"]["valor"] for a in g.edges
             if a["rel"] == "TEM_ENDERECO" and g.nodes[a["de"]]["tipo"] == "MaquinaVirtual"}
    raw = {"snyk": [], "tenable_vm": [], "tenable_cs": []}
    for a in findings:
        c, source = a["contexto"], a["event"]["dataset"].split(".", 1)[1]
        target = c["alvo"]["id"]
        base = {"@timestamp": a["@timestamp"], "event": {"dataset": a["event"]["dataset"]}}
        if "cloud" in a:
            base["cloud"] = a["cloud"]
        sev, cve = a["vulnerability"]["severity"], a["vulnerability"].get("id")
        if source == "snyk":
            issue = {"id": c["id"], "title": a["titulo"], "severity": sev,
                     "status": "open" if c["estado"] == "aberto" else "resolved"}
            if cve:
                issue["cve"] = cve
            if "exploit_publico" in c:
                issue["exploit"] = c["exploit_publico"]
            if "corrigido_na_versao" in c:
                issue["fixed_in"] = c["corrigido_na_versao"]
            doc = {**base, "issue": issue, "org": {"slug": "org-sintetica"},
                   "project": {"name": target.removeprefix("https://github.com/"), "origin": "github"}}
        elif source == "tenable_vm":
            asset = {"uuid": hashlib.md5(target.encode()).hexdigest()}
            if c["alvo"]["tipo"] == "MaquinaVirtual":
                asset["cloud"] = {"instance_id": target.rsplit("/", 1)[1]}
                asset["ipv4"] = vm_ip[target]
            else:
                asset["image"] = {"digest": f"{g.nodes[target]['props']['nome']}@{target}"}
            doc = {**base, "finding_id": c["id"], "plugin": {"name": a["titulo"]},
                   "vulnerability": {"severity": sev, **({"id": cve} if cve else {})},
                   "state": "open" if c["estado"] == "aberto" else "fixed", "asset": asset}
        else:
            doc = {**base, "finding": {"id": c["id"], "title": a["titulo"], "severity": sev,
                                       "status": "OPEN" if c["estado"] == "aberto" else "RESOLVED"},
                   "resource": {"id": target, "type": c["alvo"]["tipo"].lower()}}
        raw[source].append(doc)

    raw["inventario_computacao"] = [
        {"@timestamp": START, "observado_desde": START, "compute_id": resources[key], "principal": iid}
        for key, iid in sorted(identities.items())]

    # fonte_x: observed connections from compute to databases, with opaque field names.
    links = [
        (("pagamentos-prod", "api-checkout"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "api-antifraude"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "worker-conciliacao"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "notifica-pagamento"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-dev", "api-checkout"), ("pagamentos-dev", "db-pagamentos-dev")),
        (("synt-analytics-prod", "etl-vendas"), ("synt-analytics-prod", "sql-relatorios")),
    ]
    raw["fonte_x"] = []
    for n in range(6):
        for origin, dest in links:
            raw["fonte_x"].append({
                "ts": iso(REF - timedelta(hours=6 * n + len(raw["fonte_x"]))),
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
        "mapeamentos": [
            {"fonte": "fonte_x", "campo": "hx_ref", "tipo": "Computacao", "valor": "minusculas", "chave": "id"},
            {"fonte": "fonte_x", "campo": "dbx", "tipo": "Banco", "valor": "identidade", "chave": "id"},
        ],
        "relacoes": [
            {"fonte": "fonte_x", "de": "Computacao", "para": "Banco", "especie": "relacao_nova",
             "subtipos_de": ["Funcao", "Workload"]},
        ],
        "redescoberta": {
            "remover": {"relacao": "USA_IDENTIDADE", "regra": ["inventario_computacao", "usa_identidade"],
                        "entidade": ["snyk", "repo"]},
            "mapeamentos": [{"fonte": "snyk", "campo": "project.name", "tipo": "Repo",
                             "valor": "url_repo", "chave": "id"}],
            "relacoes": [{"fonte": "inventario_computacao", "de": "Computacao", "para": "Identidade",
                          "especie": "relacao_nova", "original": "USA_IDENTIDADE"}],
        },
        # True, but not required: the account of a finding and the ESTA_EM rule it suggests.
        "aceitaveis": {
            "mapeamentos": [{"campo": "cloud.account.id", "tipo": "Escopo"}],
            "relacoes": [{"especie": "regra", "rel": "ESTA_EM"}],
        },
        "armadilhas": [
            {"fonte": "fonte_x", "campo": "nm", "motivo": "ambiguo"},
            {"fonte": "fonte_x", "campo": "tier", "motivo": "cardinalidade"},
            {"fonte": "fonte_x", "campo": "cnt", "motivo": "sem_casamento"},
            {"fonte": "tenable_vm", "campo": "asset.uuid", "motivo": "sem_casamento"},
            {"fonte": "tenable_vm", "campo": "asset.ipv4", "motivo": "valores_ambiguos"},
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
        return sorted(a["contexto"]["id"] for a in findings
                      if a["contexto"]["estado"] == "aberto" and a["contexto"]["alvo"]["id"] in targets)

    return {
        "ip": SCENARIO_IP,
        "quando": SCENARIO_TIME,
        "dica_de_escopo": "pagamentos-prod",
        "tecnica": "T1071",
        "esperado": {
            "rede": "vpc-pagamentos-prod",
            "endereco": f"vpc-pagamentos-prod/{SCENARIO_IP}",
            "recurso": checkout,
            "pod": "api-checkout-7c9f8-x2k4q",
            "escopo": scopes["pagamentos-prod"]["id"],
            "cloud": "aws",
            "ambiente": "producao",
            "hierarquia": sorted([AWS_OU_PROD, AWS_ORG]),
            "cluster": resources[("pagamentos-prod", "eks-pagamentos")],
            "imagem": image,
            "repo": repo,
            "identidade": identity,
            "identidades_assumiveis": [cross],
            "alcance": reach,
            "bu": {"id": bu_id("Pagamentos"), "nivel_de_origem": "escopo"},
            "dono": {"id": "time-pagamentos@exemplo.test", "nivel_de_origem": "escopo"},
            "fatos": {
                "achados_do_recurso": open_findings({checkout}),
                "achados_da_imagem": open_findings({image}),
                "achados_do_repo": open_findings({repo}),
                "achados_do_alcance": open_findings(set(reach)),
                "riscos_da_bu": sorted(r["contexto"]["id"] for r in risks
                                       if bu_id("Pagamentos") in r["contexto"]["alvo"]["id"]),
                "incidentes_anteriores": sorted(i["contexto"]["id"] for i in incidents
                                                if checkout in i["contexto"]["alvo"]["id"]),
            },
        },
        "armadilhas": {
            "antes": {"quando": "2026-11-19T12:00:00Z",
                      "recurso": resources[("pagamentos-prod", "worker-conciliacao")]},
            "depois": {"quando": "2026-11-20T15:00:00Z",
                       "recurso": resources[("pagamentos-prod", "api-antifraude")]},
            "intervalo_sem_dono": "2026-11-19T22:12:00Z",
            "sem_dica_de_escopo": sorted([checkout, resources[("synt-analytics-prod", "etl-vendas")]]),
            "ip_desconhecido": "10.99.99.99",
        },
    }


def generate(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    g, scopes, resources, identities, images, repos = build_graph(rng)
    findings, incidents, risks = build_facts(rng, g, scopes, resources, images, repos)
    answer_key = build_answer_key(g, scopes, resources, identities, images, repos, findings, incidents, risks)
    raw = raw_sources(rng, g, identities, resources, findings)

    def write(name, content):
        (dest / name).write_text(
            json.dumps(content, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    write("grafo.json", {"nos": sorted(g.nodes.values(), key=lambda n: n["id"]), "arestas": g.edges})
    # The findings arrive through the raw sources and the adapters. The canonical format
    # stays only as an answer key, to check that the adapters rebuild it.
    write("gabarito_achados.json", findings)
    (dest / "brutos").mkdir(exist_ok=True)
    for source, docs in raw.items():
        write(f"brutos/{source}.json", docs)
    write("descoberta_gabarito.json", discovery_answer_key())
    old = dest / "achados.json"
    if old.exists():
        old.unlink()
    write("incidentes.json", incidents)
    write("riscos.json", risks)
    write("cenario.json", answer_key)
    with open(dest / "planilha_bus.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tipo_alvo", "escopo", "nome", "bu", "dono", "atualizado_em"])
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
