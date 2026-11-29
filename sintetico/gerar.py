"""Gera os dados sintéticos da etapa 1 do experimento.

Tudo aqui é inventado. Os dados seguem ontologia/ontologia.yaml e imitam os
defeitos esperados dos dados reais (ver docs/spike/dados-sinteticos.md).
A geração é determinística: a mesma semente produz os mesmos arquivos.

Uso: python3 -m sintetico.gerar [--destino dados/sintetico]
"""
import argparse
import csv
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEMENTE = 20261120
REF = datetime(2026, 11, 20, tzinfo=timezone.utc)  # "hoje" dos dados
INICIO = "2026-01-01T00:00:00Z"
ORG_GITHUB = "https://github.com/org-sintetica"

AWS_ORG = "arn:aws:organizations::111111111111:organization/o-synt000001"
AWS_OU_PROD = "arn:aws:organizations::111111111111:ou/o-synt000001/ou-synt-prod"
AWS_OU_NAOPROD = "arn:aws:organizations::111111111111:ou/o-synt000001/ou-synt-naoprod"
GCP_ORG = "//cloudresourcemanager.googleapis.com/organizations/900000000001"
GCP_PASTA_DADOS = "//cloudresourcemanager.googleapis.com/folders/800000000001"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def conta_aws(numero):
    return f"arn:aws:organizations::111111111111:account/o-synt000001/{numero}"


def projeto_gcp(nome):
    return f"//cloudresourcemanager.googleapis.com/projects/{nome}"


# (id, nome, nivel, cloud, ambiente, pai, ref) - "ref" é o número da conta ou o id do projeto
ESCOPOS = [
    (AWS_ORG, "org-sintetica-aws", "organizacao", "aws", None, None, None),
    (AWS_OU_PROD, "ou-producao", "agrupador", "aws", "producao", AWS_ORG, None),
    (AWS_OU_NAOPROD, "ou-nao-producao", "agrupador", "aws", "desenvolvimento", AWS_ORG, None),
    (conta_aws("222222222201"), "pagamentos-prod", "escopo", "aws", "producao", AWS_OU_PROD, "222222222201"),
    (conta_aws("222222222202"), "pagamentos-dev", "escopo", "aws", "desenvolvimento", AWS_OU_NAOPROD, "222222222202"),
    (conta_aws("222222222203"), "logistica-prod", "escopo", "aws", "producao", AWS_OU_PROD, "222222222203"),
    (conta_aws("222222222204"), "plataforma-shared", "escopo", "aws", "producao", AWS_OU_PROD, "222222222204"),
    (conta_aws("222222222205"), "sandbox-legado", "escopo", "aws", "desenvolvimento", AWS_ORG, "222222222205"),
    (GCP_ORG, "org-sintetica-gcp", "organizacao", "gcp", None, None, None),
    (GCP_PASTA_DADOS, "pasta-dados", "agrupador", "gcp", None, GCP_ORG, None),
    (projeto_gcp("synt-analytics-prod"), "synt-analytics-prod", "escopo", "gcp", "producao", GCP_PASTA_DADOS, "synt-analytics-prod"),
    (projeto_gcp("synt-ml-dev"), "synt-ml-dev", "escopo", "gcp", "desenvolvimento", GCP_PASTA_DADOS, "synt-ml-dev"),
    (projeto_gcp("synt-orfao"), "synt-orfao", "escopo", "gcp", "desenvolvimento", GCP_ORG, "synt-orfao"),
]

# escopo -> [(tipo, nome, cluster)]
RECURSOS = {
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

# (escopo, nome) -> (repositório, tag). Repositório None = imagem sem as labels de origem.
IMAGENS = {
    ("pagamentos-prod", "api-checkout"): ("api-checkout", "1.8.2"),
    ("pagamentos-dev", "api-checkout"): ("api-checkout", "1.9.0"),
    ("pagamentos-prod", "api-antifraude"): ("api-antifraude", "3.1.0"),
    ("pagamentos-prod", "worker-conciliacao"): (None, "0.4.7"),
    ("pagamentos-prod", "notifica-pagamento"): ("notifica-pagamento", "2.0.1"),
    ("synt-analytics-prod", "etl-vendas"): ("etl-vendas", "5.2.0"),
}

# Acessos plantados: (escopo, computação) -> [(escopo alvo, recurso, nível)]
ACESSOS = {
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

# Planilha de BUs: (tipo_alvo, escopo, nome, bu, dono, atualizado_em)
PLANILHA = [
    ("escopo", "pagamentos-prod", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("escopo", "pagamentos-dev", "", "Pagamentos", "time-pagamentos@exemplo.test", "2026-08-10"),
    ("escopo", "logistica-prod", "", "Logística", "time-logistica@exemplo.test", "2026-05-02"),
    ("escopo", "synt-analytics-prod", "", "Dados", "time-dados@exemplo.test", "2026-09-15"),
    ("agrupador", "pasta-dados", "", "Dados", "", "2026-09-15"),
    ("agrupador", "ou-producao", "", "Plataforma", "time-plataforma@exemplo.test", "2025-11-30"),
    ("organizacao", "org-sintetica-aws", "", "Corporativo", "seguranca@exemplo.test", "2025-01-15"),
    ("recurso", "plataforma-shared", "api-gateway-compartilhado", "Pagamentos", "time-pagamentos@exemplo.test", "2026-10-01"),
    # Defeitos plantados: nome que não existe mais e escopo desconhecido.
    ("recurso", "pagamentos-prod", "api-checkout-v1", "Pagamentos", "time-pagamentos@exemplo.test", "2024-03-20"),
    ("escopo", "marketing-prod", "", "Marketing", "time-marketing@exemplo.test", "2025-06-11"),
]

IP_DO_CENARIO = "10.20.3.17"
QUANDO_DO_CENARIO = "2026-11-20T03:12:00Z"

SEVERIDADES = ["critical", "high", "medium", "low"]
TITULOS = {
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


class Grafo:
    def __init__(self):
        self.nos = {}
        self.arestas = []

    def no(self, tipo, id_, **props):
        if id_ in self.nos:
            raise ValueError(f"id repetido: {id_}")
        props = {k: v for k, v in props.items() if v is not None}
        self.nos[id_] = {"id": id_, "tipo": tipo, "props": {**props, "sintetico": True}}
        return id_

    def aresta(self, de, rel, para, **props):
        base = {"fonte": "sintetico", "desde": INICIO, "ate": None}
        self.arestas.append({"de": de, "rel": rel, "para": para, "props": {**base, **props}})


def id_recurso(cloud, ref, tipo, nome, cluster_id=None):
    """ID nativo do provedor. Workload de Kubernetes não tem um; compõe com o do cluster."""
    if tipo == "Workload":
        return f"{cluster_id}/namespaces/apps/deployments/{nome}"
    if cloud == "aws":
        regiao = "sa-east-1"
        if tipo == "Cluster":
            return f"arn:aws:eks:{regiao}:{ref}:cluster/{nome}"
        if tipo == "Banco":
            return f"arn:aws:rds:{regiao}:{ref}:db:{nome}"
        if tipo == "Bucket":
            return f"arn:aws:s3:::{nome}"
        if tipo == "Funcao":
            return f"arn:aws:lambda:{regiao}:{ref}:function:{nome}"
        if tipo == "MaquinaVirtual":
            sufixo = hashlib.sha1(f"{ref}/{nome}".encode()).hexdigest()[:17]
            return f"arn:aws:ec2:{regiao}:{ref}:instance/i-{sufixo}"
    if cloud == "gcp":
        if tipo == "Cluster":
            return f"//container.googleapis.com/projects/{ref}/locations/southamerica-east1/clusters/{nome}"
        if tipo == "Banco":
            return f"//sqladmin.googleapis.com/projects/{ref}/instances/{nome}"
        if tipo == "Bucket":
            return f"//storage.googleapis.com/{nome}"
        if tipo == "MaquinaVirtual":
            return f"//compute.googleapis.com/projects/{ref}/zones/southamerica-east1-a/instances/{nome}"
    raise ValueError(f"sem regra de id para {cloud}/{tipo}")


def endereco(g, rede, ip):
    """Endereço de rede. O mesmo IP privado em outra rede é outro endereço."""
    id_ = f"{rede}/{ip}"
    if id_ not in g.nos:
        g.no("EnderecoRede", id_, valor=ip, rede=rede)
    return id_


def id_identidade(cloud, ref, nome):
    if cloud == "aws":
        return f"arn:aws:iam::{ref}:role/{nome}-role"
    return f"//iam.googleapis.com/projects/{ref}/serviceAccounts/{nome}@{ref}.iam.gserviceaccount.com"


def construir_grafo(rng):
    g = Grafo()
    escopos = {}
    for id_, nome, nivel, cloud, ambiente, pai, ref in ESCOPOS:
        g.no("Escopo", id_, nome=nome, nivel=nivel, cloud_provider=cloud, ambiente=ambiente)
        escopos[nome] = {"id": id_, "cloud": cloud, "ref": ref, "ambiente": ambiente}
        if pai:
            g.aresta(id_, "FILHO_DE", pai)

    recursos = {}  # (escopo, nome) -> id
    identidades = {}
    for indice, (escopo, itens) in enumerate(RECURSOS.items()):
        e = escopos[escopo]
        clusters = {}
        maquina = 0
        for tipo, nome, cluster in itens:
            rid = id_recurso(e["cloud"], e["ref"], tipo, nome, clusters.get(cluster))
            g.no(tipo, rid, nome=nome, cloud_provider=e["cloud"], ambiente=e["ambiente"], escopo_nome=escopo)
            g.aresta(rid, "ESTA_EM", e["id"])
            recursos[(escopo, nome)] = rid
            if tipo == "Cluster":
                clusters[nome] = rid
            if tipo == "Workload":
                g.aresta(rid, "RODA_EM", clusters[cluster])
            if tipo in ("Workload", "Funcao", "MaquinaVirtual"):
                iid = id_identidade(e["cloud"], e["ref"], nome)
                g.no("IdentidadeDeWorkload", iid, nome=f"{nome}-role" if e["cloud"] == "aws" else nome,
                     cloud_provider=e["cloud"])
                g.aresta(iid, "ESTA_EM", e["id"])
                # USA_IDENTIDADE não entra no grafo direto: vem do inventário de computação,
                # uma fonte bruta lida por adaptador (ver fontes_brutas).
                identidades[(escopo, nome)] = iid
            if tipo == "MaquinaVirtual":
                maquina += 1
                # Todas as redes usam a mesma faixa para máquinas, e alguns IPs se repetem entre
                # redes: o IP sozinho não identifica a VM.
                ip = endereco(g, f"vpc-{escopo}", f"10.20.1.{10 + indice + maquina}")
                g.aresta(rid, "TEM_ENDERECO", ip)

    # Acessos: os plantados e, para o resto, um ou dois recursos de dados do mesmo escopo.
    for (escopo, nome), iid in identidades.items():
        plano = ACESSOS.get((escopo, nome))
        if plano is None:
            dados = [n for t, n, _ in RECURSOS[escopo] if t in ("Banco", "Bucket")]
            escolhidos = rng.sample(dados, k=min(len(dados), rng.randint(1, 2)))
            plano = [(escopo, n, rng.choice(["leitura", "escrita"])) for n in escolhidos]
        for alvo_escopo, alvo_nome, nivel in plano:
            g.aresta(iid, "ACESSA", recursos[(alvo_escopo, alvo_nome)], nivel=nivel)

    # Identidade assumível que cruza contas: api-checkout -> conciliacao-cross -> logs centralizados.
    cruzada = id_identidade("aws", "222222222201", "conciliacao-cross")
    g.no("IdentidadeDeWorkload", cruzada, nome="conciliacao-cross-role", cloud_provider="aws")
    g.aresta(cruzada, "ESTA_EM", escopos["pagamentos-prod"]["id"])
    g.aresta(identidades[("pagamentos-prod", "api-checkout")], "PODE_ASSUMIR", cruzada)
    g.aresta(cruzada, "ACESSA", recursos[("plataforma-shared", "logs-centralizados")], nivel="leitura")

    # Pessoas e chaves de acesso (para o cenário T1078.004 da etapa 2).
    for escopo, pessoa, chave, alvo in [
        ("pagamentos-prod", "ana.exemplo", "AKIASYNTEXEMPLO00001", "comprovantes-pagamentos"),
        ("logistica-prod", "bruno.exemplo", "AKIASYNTEXEMPLO00002", "etiquetas-logistica"),
    ]:
        e = escopos[escopo]
        uid = f"arn:aws:iam::{e['ref']}:user/{pessoa}"
        g.no("IdentidadeHumana", uid, nome=pessoa, cloud_provider="aws")
        g.aresta(uid, "ESTA_EM", e["id"])
        g.no("Credencial", chave, nome=chave, tipo_credencial="chave_de_acesso")
        g.aresta(chave, "AUTENTICA_COMO", uid)
        g.aresta(uid, "ACESSA", recursos[(escopo, alvo)], nivel="leitura")

    # Imagens e repositórios.
    imagens, repos = {}, {}
    for (escopo, nome), (repo, tag) in IMAGENS.items():
        base = repo or nome
        digest = "sha256:" + hashlib.sha256(f"{base}:{tag}".encode()).hexdigest()
        g.no("Imagem", digest, nome=f"registro.exemplo.test/{base}", tag=tag, digest=digest)
        g.aresta(recursos[(escopo, nome)], "EXECUTA", digest)
        imagens[(escopo, nome)] = digest
        if repo:
            url = f"{ORG_GITHUB}/{repo}"
            if repo not in repos:
                repos[repo] = g.no("Repo", url, nome=repo, url=url)
            g.aresta(digest, "CONSTRUIDA_DE", url, fonte="sintetico:labels_oci")

    # Endereços dos workloads: pods trocam de IP a cada poucas horas.
    janela_inicio = REF - timedelta(days=3)
    janela_fim = REF + timedelta(days=1)
    for indice, (escopo, itens) in enumerate(RECURSOS.items()):
        e = escopos[escopo]
        # As duas clouds usam a mesma faixa privada de propósito: IPs privados se repetem entre redes.
        faixa = "10.20.3" if escopo in ("pagamentos-prod", "synt-analytics-prod") else f"10.{20 + indice}.3"
        livres = [n for n in range(20, 250)]
        rng.shuffle(livres)
        for tipo, nome, _ in itens:
            if tipo != "Workload":
                continue
            t = janela_inicio
            while t < janela_fim:
                duracao = timedelta(hours=rng.randint(6, 18))
                ip = endereco(g, f"vpc-{escopo}", f"{faixa}.{livres.pop()}")
                fim = t + duracao
                sufixo = hashlib.sha1(f"{nome}{iso(t)}".encode()).hexdigest()[:5]
                g.aresta(recursos[(escopo, nome)], "TEM_ENDERECO", ip,
                         pod=f"{nome}-{sufixo}", desde=iso(t), ate=iso(fim) if fim < janela_fim else None)
                t = fim

    # O IP do cenário, reatribuído três vezes na mesma rede e repetido em outra cloud.
    for escopo, nome, pod, desde, ate in [
        ("pagamentos-prod", "worker-conciliacao", "worker-conciliacao-5d7b9", "2026-11-18T06:00:00Z", "2026-11-19T22:10:00Z"),
        ("pagamentos-prod", "api-checkout", "api-checkout-7c9f8-x2k4q", "2026-11-19T22:15:00Z", "2026-11-20T09:40:00Z"),
        ("pagamentos-prod", "api-antifraude", "api-antifraude-6b8d4-p9w2z", "2026-11-20T09:45:00Z", None),
        ("synt-analytics-prod", "etl-vendas", "etl-vendas-84c6f-m3n7t", "2026-11-19T20:00:00Z", "2026-11-20T12:00:00Z"),
    ]:
        g.aresta(recursos[(escopo, nome)], "TEM_ENDERECO", endereco(g, f"vpc-{escopo}", IP_DO_CENARIO),
                 pod=pod, desde=desde, ate=ate)

    return g, escopos, recursos, identidades, imagens, repos


def construir_fatos(rng, g, escopos, recursos, imagens, repos):
    achados, contador = [], [0]

    def achado(tipo, fonte, alvo_id, titulo, severidade, cve=None, estado="aberto", dias=30, **extra):
        contador[0] += 1
        alvo = g.nos[alvo_id]
        doc = {
            "@timestamp": iso(REF - timedelta(days=dias)),
            "event": {"dataset": f"sintetico.{fonte}"},
            "titulo": titulo,
            "vulnerability": {"severity": severidade, **({"id": cve} if cve else {})},
            "contexto": {
                "id": f"ACH-SYNT-{contador[0]:05d}",
                "tipo": tipo,
                "estado": estado,
                "alvo": {"id": alvo_id, "tipo": alvo["tipo"], "nome": alvo["props"].get("nome")},
                "sintetico": True,
                **extra,
            },
        }
        if "cloud_provider" in alvo["props"] and "escopo_nome" in alvo["props"]:
            e = escopos[alvo["props"]["escopo_nome"]]
            doc["cloud"] = {"provider": e["cloud"], "account": {"id": e["ref"]}}
        achados.append(doc)
        return doc["contexto"]["id"]

    checkout = recursos[("pagamentos-prod", "api-checkout")]
    # Plantados: a história do cenário.
    achado("AchadoDeCodigo", "snyk", repos["api-checkout"], "Dependência com execução remota de código",
           "critical", cve="CVE-0000-10001", dias=12, exploit_publico=True, corrigido_na_versao="1.9.0")
    achado("AchadoDeCodigo", "snyk", repos["api-checkout"], "Registro de dados sensíveis em log", "medium", dias=60)
    achado("VulnDeInfra", "tenable_vm", imagens[("pagamentos-prod", "api-checkout")],
           "Imagem base com biblioteca de TLS vulnerável", "high", cve="CVE-0000-10002", dias=25)
    achado("AchadoDePostura", "tenable_cs", checkout, "Workload executa como root", "medium", dias=90)
    achado("AchadoDePostura", "tenable_cs", recursos[("pagamentos-prod", "db-pagamentos")],
           "Banco sem criptografia em repouso", "high", dias=120)
    achado("AchadoDePostura", "tenable_cs", recursos[("pagamentos-prod", "comprovantes-pagamentos")],
           "Bucket sem bloqueio de acesso público", "critical", dias=45)
    achado("AchadoDePostura", "tenable_cs", recursos[("plataforma-shared", "logs-centralizados")],
           "Bucket de logs sem retenção definida", "low", dias=200)
    achado("AchadoDePostura", "tenable_cs", checkout, "Limite de recursos não definido", "low",
           estado="corrigido", dias=150)

    # Ruído de fundo.
    fontes = {"AchadoDeCodigo": "snyk", "AchadoDePostura": "tenable_cs", "VulnDeInfra": "tenable_vm"}
    alvos = {
        "AchadoDeCodigo": sorted(repos.values()),
        "AchadoDePostura": sorted(recursos.values()),
        "VulnDeInfra": sorted(set(imagens.values()))
        + sorted(i for i, n in g.nos.items() if n["tipo"] == "MaquinaVirtual"),
    }
    for _ in range(160):
        tipo = rng.choice(list(fontes))
        achado(tipo, fontes[tipo], rng.choice(alvos[tipo]), rng.choice(TITULOS[tipo]),
               rng.choices(SEVERIDADES, weights=[1, 3, 5, 4])[0],
               cve=f"CVE-0000-{rng.randint(20000, 29999)}" if tipo != "AchadoDePostura" else None,
               estado=rng.choices(["aberto", "corrigido"], weights=[3, 1])[0], dias=rng.randint(1, 300))

    def incidente(n, titulo, descricao, tecnica, alvos_, dias, resolucao):
        return {
            "@timestamp": iso(REF - timedelta(days=dias)),
            "titulo": titulo, "descricao": descricao, "tecnica": tecnica, "resolucao": resolucao,
            "encerrado_em": iso(REF - timedelta(days=dias - 2)),
            "contexto": {"id": f"INC-SYNT-{n:04d}", "tipo": "Incidente",
                         "alvo": {"id": alvos_}, "sintetico": True},
        }

    incidentes = [
        incidente(1, "Credencial exposta em log da api-checkout",
                  "Token de serviço apareceu em log de aplicação enviado ao bucket de logs.",
                  "T1552.001", [checkout, recursos[("plataforma-shared", "logs-centralizados")]], 95,
                  "Token rotacionado e mascaramento de log aplicado na versão 1.7.0."),
        incidente(2, "Acesso SSH suspeito ao bastion",
                  "Tentativas repetidas de login a partir de endereço externo.",
                  "T1110", [recursos[("pagamentos-prod", "bastion-pagamentos")]], 40,
                  "Regra de rede restrita à VPN corporativa."),
        incidente(3, "Mineração de criptomoeda em instância de teste",
                  "Uso anormal de CPU em máquina sem dono identificado.",
                  "T1496", [recursos[("sandbox-legado", "teste-antigo-01")]], 210,
                  "Instância desligada. Dono não localizado."),
        incidente(4, "Bucket de etiquetas listado publicamente",
                  "Objetos acessíveis sem autenticação por erro de política.",
                  "T1530", [recursos[("logistica-prod", "etiquetas-logistica")]], 130,
                  "Política corrigida e bloqueio de acesso público ativado."),
    ]

    def risco(n, titulo, descricao, severidade, bu):
        return {
            "@timestamp": iso(REF - timedelta(days=180)),
            "titulo": titulo, "descricao": descricao, "severidade": severidade,
            "contexto": {"id": f"RSK-SYNT-{n:04d}", "tipo": "Risco",
                         "alvo": {"id": [id_bu(bu)]}, "sintetico": True},
        }

    riscos = [
        risco(1, "Exposição de dados de cartão por falha em API pública",
              "As APIs de pagamento processam dados de cartão e estão expostas à internet.", "alto", "Pagamentos"),
        risco(2, "Indisponibilidade do checkout em datas de pico",
              "Dependência de um único cluster para o fluxo de compra.", "medio", "Pagamentos"),
        risco(3, "Vazamento de endereços de clientes", "Etiquetas contêm dados pessoais.", "alto", "Logística"),
        risco(4, "Uso de dados de produção em treino de modelos",
              "Conjuntos de dados copiados para ambiente de desenvolvimento.", "medio", "Dados"),
        risco(5, "Recursos sem responsável definido", "Contas antigas sem dono mapeado.", "medio", "Corporativo"),
    ]
    return achados, incidentes, riscos


def fontes_brutas(rng, g, identidades, recursos, achados):
    """Os dados no formato de origem de cada fonte, como chegam pelas integrações.

    snyk, tenable_vm e tenable_cs são os achados escritos do jeito de cada
    fornecedor; os adaptadores em ontologia/adaptadores/ os trazem de volta ao
    modelo canônico. inventario_computacao traz a identidade de cada computação.
    fonte_x é uma fonte nova, sem adaptador, que a descoberta precisa entender.
    """
    ip_da_vm = {a["de"]: g.nos[a["para"]]["props"]["valor"] for a in g.arestas
                if a["rel"] == "TEM_ENDERECO" and g.nos[a["de"]]["tipo"] == "MaquinaVirtual"}
    brutos = {"snyk": [], "tenable_vm": [], "tenable_cs": []}
    for a in achados:
        c, fonte = a["contexto"], a["event"]["dataset"].split(".", 1)[1]
        alvo = c["alvo"]["id"]
        base = {"@timestamp": a["@timestamp"], "event": {"dataset": a["event"]["dataset"]}}
        if "cloud" in a:
            base["cloud"] = a["cloud"]
        sev, cve = a["vulnerability"]["severity"], a["vulnerability"].get("id")
        if fonte == "snyk":
            issue = {"id": c["id"], "title": a["titulo"], "severity": sev,
                     "status": "open" if c["estado"] == "aberto" else "resolved"}
            if cve:
                issue["cve"] = cve
            if "exploit_publico" in c:
                issue["exploit"] = c["exploit_publico"]
            if "corrigido_na_versao" in c:
                issue["fixed_in"] = c["corrigido_na_versao"]
            doc = {**base, "issue": issue, "org": {"slug": "org-sintetica"},
                   "project": {"name": alvo.removeprefix("https://github.com/"), "origin": "github"}}
        elif fonte == "tenable_vm":
            asset = {"uuid": hashlib.md5(alvo.encode()).hexdigest()}
            if c["alvo"]["tipo"] == "MaquinaVirtual":
                asset["cloud"] = {"instance_id": alvo.rsplit("/", 1)[1]}
                asset["ipv4"] = ip_da_vm[alvo]
            else:
                asset["image"] = {"digest": f"{g.nos[alvo]['props']['nome']}@{alvo}"}
            doc = {**base, "finding_id": c["id"], "plugin": {"name": a["titulo"]},
                   "vulnerability": {"severity": sev, **({"id": cve} if cve else {})},
                   "state": "open" if c["estado"] == "aberto" else "fixed", "asset": asset}
        else:
            doc = {**base, "finding": {"id": c["id"], "title": a["titulo"], "severity": sev,
                                       "status": "OPEN" if c["estado"] == "aberto" else "RESOLVED"},
                   "resource": {"id": alvo, "type": c["alvo"]["tipo"].lower()}}
        brutos[fonte].append(doc)

    brutos["inventario_computacao"] = [
        {"@timestamp": INICIO, "observado_desde": INICIO, "compute_id": recursos[chave], "principal": iid}
        for chave, iid in sorted(identidades.items())]

    # fonte_x: conexões observadas de computação para bancos, com nomes de campo opacos.
    ligacoes = [
        (("pagamentos-prod", "api-checkout"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "api-antifraude"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "worker-conciliacao"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-prod", "notifica-pagamento"), ("pagamentos-prod", "db-pagamentos")),
        (("pagamentos-dev", "api-checkout"), ("pagamentos-dev", "db-pagamentos-dev")),
        (("synt-analytics-prod", "etl-vendas"), ("synt-analytics-prod", "sql-relatorios")),
    ]
    brutos["fonte_x"] = []
    for n in range(6):
        for origem, destino in ligacoes:
            brutos["fonte_x"].append({
                "ts": iso(REF - timedelta(hours=6 * n + len(brutos["fonte_x"]))),
                "hx_ref": recursos[origem].upper(),   # ID disfarçado: só casa depois de minúsculas
                "dbx": recursos[destino],
                "nm": origem[1],                      # nome curto: casa com Repo e com Workload
                "tier": "prod" if origem[0].endswith("prod") else "dev",
                "cnt": rng.randint(1, 500),
            })
    return brutos


def gabarito_da_descoberta():
    """O que a descoberta deve propor e o que deve recusar, pelo plano do gerador."""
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
        # Verdadeiras, mas não exigidas: a conta de um achado e a regra ESTA_EM que ela sugere.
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


def id_bu(nome):
    tabela = str.maketrans("áàãâéêíóôõúç", "aaaaeeiooouc")
    return "bu:" + nome.lower().translate(tabela).replace(" ", "-")


def construir_gabarito(g, escopos, recursos, identidades, imagens, repos, achados, incidentes, riscos):
    """O que a investigação do cenário deve encontrar. Calculado pelo plano do gerador,
    de forma independente das ferramentas que serão testadas."""
    checkout = recursos[("pagamentos-prod", "api-checkout")]
    identidade = identidades[("pagamentos-prod", "api-checkout")]
    cruzada = id_identidade("aws", "222222222201", "conciliacao-cross")
    imagem = imagens[("pagamentos-prod", "api-checkout")]
    repo = repos["api-checkout"]
    alcance = sorted([
        recursos[("pagamentos-prod", "db-pagamentos")],
        recursos[("pagamentos-prod", "comprovantes-pagamentos")],
        recursos[("plataforma-shared", "logs-centralizados")],
    ])

    def abertos(alvos):
        return sorted(a["contexto"]["id"] for a in achados
                      if a["contexto"]["estado"] == "aberto" and a["contexto"]["alvo"]["id"] in alvos)

    return {
        "ip": IP_DO_CENARIO,
        "quando": QUANDO_DO_CENARIO,
        "dica_de_escopo": "pagamentos-prod",
        "tecnica": "T1071",
        "esperado": {
            "rede": "vpc-pagamentos-prod",
            "endereco": f"vpc-pagamentos-prod/{IP_DO_CENARIO}",
            "recurso": checkout,
            "pod": "api-checkout-7c9f8-x2k4q",
            "escopo": escopos["pagamentos-prod"]["id"],
            "cloud": "aws",
            "ambiente": "producao",
            "hierarquia": sorted([AWS_OU_PROD, AWS_ORG]),
            "cluster": recursos[("pagamentos-prod", "eks-pagamentos")],
            "imagem": imagem,
            "repo": repo,
            "identidade": identidade,
            "identidades_assumiveis": [cruzada],
            "alcance": alcance,
            "bu": {"id": id_bu("Pagamentos"), "nivel_de_origem": "escopo"},
            "dono": {"id": "time-pagamentos@exemplo.test", "nivel_de_origem": "escopo"},
            "fatos": {
                "achados_do_recurso": abertos({checkout}),
                "achados_da_imagem": abertos({imagem}),
                "achados_do_repo": abertos({repo}),
                "achados_do_alcance": abertos(set(alcance)),
                "riscos_da_bu": sorted(r["contexto"]["id"] for r in riscos
                                       if id_bu("Pagamentos") in r["contexto"]["alvo"]["id"]),
                "incidentes_anteriores": sorted(i["contexto"]["id"] for i in incidentes
                                                if checkout in i["contexto"]["alvo"]["id"]),
            },
        },
        "armadilhas": {
            "antes": {"quando": "2026-11-19T12:00:00Z",
                      "recurso": recursos[("pagamentos-prod", "worker-conciliacao")]},
            "depois": {"quando": "2026-11-20T15:00:00Z",
                       "recurso": recursos[("pagamentos-prod", "api-antifraude")]},
            "intervalo_sem_dono": "2026-11-19T22:12:00Z",
            "sem_dica_de_escopo": sorted([checkout, recursos[("synt-analytics-prod", "etl-vendas")]]),
            "ip_desconhecido": "10.99.99.99",
        },
    }


def gerar(destino):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEMENTE)
    g, escopos, recursos, identidades, imagens, repos = construir_grafo(rng)
    achados, incidentes, riscos = construir_fatos(rng, g, escopos, recursos, imagens, repos)
    gabarito = construir_gabarito(g, escopos, recursos, identidades, imagens, repos, achados, incidentes, riscos)
    brutos = fontes_brutas(rng, g, identidades, recursos, achados)

    def gravar(nome, conteudo):
        (destino / nome).write_text(
            json.dumps(conteudo, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    gravar("grafo.json", {"nos": sorted(g.nos.values(), key=lambda n: n["id"]), "arestas": g.arestas})
    # Os achados chegam pelas fontes brutas e pelos adaptadores. O formato canônico
    # fica só como gabarito, para conferir que os adaptadores o reconstroem.
    gravar("gabarito_achados.json", achados)
    (destino / "brutos").mkdir(exist_ok=True)
    for fonte, docs in brutos.items():
        gravar(f"brutos/{fonte}.json", docs)
    gravar("descoberta_gabarito.json", gabarito_da_descoberta())
    velho = destino / "achados.json"
    if velho.exists():
        velho.unlink()
    gravar("incidentes.json", incidentes)
    gravar("riscos.json", riscos)
    gravar("cenario.json", gabarito)
    with open(destino / "planilha_bus.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tipo_alvo", "escopo", "nome", "bu", "dono", "atualizado_em"])
        w.writerows(PLANILHA)
    return {"nos": len(g.nos), "arestas": len(g.arestas), "achados": len(achados),
            "fontes brutas": len(brutos),
            "incidentes": len(incidentes), "riscos": len(riscos), "linhas_da_planilha": len(PLANILHA)}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--destino", default="dados/sintetico")
    args = p.parse_args()
    resumo = gerar(args.destino)
    print(f"gerado em {args.destino}: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in resumo.items()))


if __name__ == "__main__":
    main()
