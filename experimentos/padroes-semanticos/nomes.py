"""Tradução dos nomes da ontologia para inglês e caminhos do experimento."""
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROJETO = AQUI.parent.parent
NS = "https://example.org/security#"
SEMENTE = 42

TIPOS = {
    "Recurso": "Resource", "Computacao": "Compute", "MaquinaVirtual": "VirtualMachine",
    "Workload": "Workload", "Funcao": "Function", "Cluster": "Cluster", "Dados": "DataStore",
    "Banco": "Database", "Bucket": "Bucket", "Rede": "Network", "Identidade": "Identity",
    "IdentidadeHumana": "HumanIdentity", "IdentidadeDeWorkload": "WorkloadIdentity",
    "Credencial": "Credential", "Escopo": "Scope", "BU": "BusinessUnit", "Responsavel": "Owner",
    "Repo": "Repository", "Imagem": "Image", "Servico": "Service", "EnderecoRede": "NetworkAddress",
    "Achado": "Finding", "AchadoDeCodigo": "CodeFinding", "AchadoDePostura": "PostureFinding",
    "VulnDeInfra": "InfraVulnerability", "Incidente": "Incident", "Risco": "Risk",
}
RELACOES = {
    "AUTENTICA_COMO": "authenticatesAs", "PODE_ASSUMIR": "canAssume", "ACESSA": "accesses",
    "ESTA_EM": "locatedIn", "FILHO_DE": "childOf", "PERTENCE_A": "belongsTo", "TEM_DONO": "ownedBy",
    "EXECUTA": "runsImage", "RODA_EM": "runsOn", "USA_IDENTIDADE": "usesIdentity",
    "CONSTRUIDA_DE": "builtFrom", "PARTE_DE": "partOf", "TEM_ENDERECO": "hasAddress",
    "AFETA": "affects", "ENVOLVE": "involves", "REFERE_SE_A": "refersTo",
}
PROPS = {
    "nome": "name", "ambiente": "environment", "cloud_provider": "cloudProvider",
    "escopo_nome": "scopeName", "nivel": "level", "sintetico": "synthetic", "digest": "digest",
    "tag": "tag", "url": "url", "rede": "network", "valor": "value",
    "tipo_credencial": "credentialType", "fonte": "source", "desde": "since", "ate": "until",
    "confianca": "confidence", "nivel_de_origem": "originLevel", "pod": "pod", "regra": "rule",
    "ontologia_versao": "ontologyVersion",
}
ARMAZENAMENTOS = {"grafo": "Graph", "fatos": "Facts", "eventos": "Events"}


def tipo_en(nome):
    return TIPOS.get(nome, nome)


def rel_en(nome):
    return RELACOES.get(nome) or "".join(
        p.lower() if i == 0 else p.capitalize() for i, p in enumerate(nome.split("_")))


def prop_en(nome):
    return PROPS.get(nome, nome)
