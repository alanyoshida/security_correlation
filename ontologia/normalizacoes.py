"""Normalizações que um adaptador pode usar, em lista fechada.

Casar o valor bruto de uma fonte com o ID de uma entidade tem duas metades:

  valor  transforma o valor bruto do campo (por exemplo, "org/repo" vira a URL)
  chave  extrai de cada entidade do grafo a chave com que o valor é comparado
         (por exemplo, o último trecho de um ARN, que é o ID da instância)

Há casamento quando valor(campo) é igual a chave(entidade). As duas listas são
fechadas: o validador recusa qualquer nome fora delas.
"""
import re

HOST_PADRAO_DE_REPO = "github.com"


def identidade(v):
    return v


def minusculas(v):
    return v.lower()


def url_repo(v):
    """Aceita "org/repo", "git@host:org/repo.git" e "https://host/org/repo(.git)"."""
    v = v.strip()
    m = re.fullmatch(r"git@([^:]+):(.+?)(?:\.git)?/?", v)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    m = re.fullmatch(r"https?://([^/]+)/(.+?)(?:\.git)?/?", v)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    if re.fullmatch(r"[\w.-]+/[\w.-]+", v):
        return f"https://{HOST_PADRAO_DE_REPO}/{v}"
    return None


def sem_prefixo_digest(v):
    """"registro/imagem@sha256:abc" vira "sha256:abc"."""
    m = re.search(r"(sha256:[0-9a-f]{64})$", v)
    return m.group(1) if m else None


def chave_id(entidade):
    return entidade["id"]


def chave_id_minusculo(entidade):
    return entidade["id"].lower()


def chave_ultimo_segmento(entidade):
    partes = [p for p in re.split(r"[/:]", entidade["id"]) if p]
    return partes[-1] if partes else None


def chave_nome(entidade):
    return entidade.get("nome")


VALOR = {
    "identidade": identidade,
    "minusculas": minusculas,
    "url_repo": url_repo,
    "sem_prefixo_digest": sem_prefixo_digest,
}

CHAVE = {
    "id": chave_id,
    "id_minusculo": chave_id_minusculo,
    "ultimo_segmento": chave_ultimo_segmento,
    "nome": chave_nome,
}

# Ordem de preferência quando duas combinações casam igualmente bem: a mais simples primeiro.
COMBINACOES = [(v, c) for c in CHAVE for v in VALOR]


def aplicar_valor(nome, bruto):
    if bruto is None:
        return None
    resultado = VALOR[nome](str(bruto))
    return resultado or None
