"""Perfil dos campos de um índice bruto, lido do Elasticsearch por mapping e agregações."""
import re
from collections import Counter

FORMAS = [
    ("arn_aws", re.compile(r"^arn:aws:", re.I)),
    ("recurso_gcp", re.compile(r"^//[\w.-]+\.googleapis\.com/", re.I)),
    ("id_instancia_aws", re.compile(r"^i-[0-9a-f]{8,}$")),
    ("digest", re.compile(r"sha256:[0-9a-f]{64}$")),
    ("ipv4", re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")),
    ("email", re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]+$", re.I)),
    ("url_git", re.compile(r"^(git@|https?://)[^/]+[:/][\w.-]+/[\w.-]+")),
    ("caminho_de_repo", re.compile(r"^[\w.-]+/[\w.-]+$")),
    ("numero", re.compile(r"^\d+$")),
]

TIPOS_ACEITOS = {"keyword", "long", "integer", "short"}
PREFIXOS_IGNORADOS = ("carga.",)  # metadados da carga, não da fonte


def forma(valor):
    for nome, padrao in FORMAS:
        if padrao.search(valor):
            return nome
    return "texto"


def campos(fatos, indice):
    """[(campo, campo agregável, tipo)] dos campos folha que podem identificar algo, e os campos de data."""
    mapping = fatos.chamar("GET", f"{indice}/_mapping")
    props = next(iter(mapping.values()))["mappings"].get("properties", {})
    saida, datas = [], []

    def andar(prefixo, ps):
        for nome, spec in sorted(ps.items()):
            caminho = f"{prefixo}{nome}"
            if "properties" in spec:
                andar(f"{caminho}.", spec["properties"])
                continue
            if caminho.startswith(PREFIXOS_IGNORADOS):
                continue
            tipo = spec.get("type")
            if tipo == "date":
                datas.append(caminho)
            elif tipo in TIPOS_ACEITOS:
                saida.append((caminho, caminho, tipo))
            elif tipo == "text" and "keyword" in (spec.get("fields") or {}):
                saida.append((caminho, f"{caminho}.keyword", "text"))

    andar("", props)
    return saida, datas


def valores_distintos(fatos, indice, campo_agregavel, maximo):
    valores, depois = [], None
    while len(valores) < maximo:
        comp = {"size": min(1000, maximo - len(valores)), "sources": [{"v": {"terms": {"field": campo_agregavel}}}]}
        if depois:
            comp["after"] = depois
        resp = fatos.chamar("POST", f"{indice}/_search", {"size": 0, "aggs": {"c": {"composite": comp}}})
        baldes = resp["aggregations"]["c"]["buckets"]
        valores += [str(b["key"]["v"]) for b in baldes]
        depois = resp["aggregations"]["c"].get("after_key")
        if not depois or not baldes:
            break
    return sorted(valores)


def perfilar(fatos, indice, limites):
    """{campo: perfil} de todos os campos candidatos do índice. Determinístico para os mesmos dados."""
    lista, datas = campos(fatos, indice)
    total = fatos.chamar("GET", f"{indice}/_count")["count"]
    perfis = {}
    for campo, agregavel, tipo in lista:
        resp = fatos.chamar("POST", f"{indice}/_search", {"size": 0, "aggs": {
            "presentes": {"value_count": {"field": agregavel}}}})
        presentes = resp["aggregations"]["presentes"]["value"]
        valores = valores_distintos(fatos, indice, agregavel, limites["max_distintos"])
        formas = Counter(forma(v) for v in valores)
        principal, quantos = (formas.most_common(1)[0] if formas else ("vazio", 0))
        perfis[campo] = {
            "campo": campo,
            "tipo_es": tipo,
            "documentos": total,
            "presentes": presentes,
            "ausencia": round(1 - presentes / total, 3) if total else 1.0,
            "distintos": len(valores),
            "forma": principal,
            "parcela_da_forma": round(quantos / len(valores), 3) if valores else 0.0,
            "amostra": valores[: limites["amostras"]],
            "valores": valores,
        }
    return perfis, datas
