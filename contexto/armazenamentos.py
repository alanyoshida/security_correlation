"""Clientes mínimos de Neo4j e Elasticsearch, só com a biblioteca padrão.

As senhas vêm do arquivo .env na raiz do projeto ou do ambiente.
"""
import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def configuracao():
    """Variáveis do .env, sobrepostas pelas do ambiente."""
    valores = {}
    arquivo = RAIZ / ".env"
    if arquivo.exists():
        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                chave, valor = linha.split("=", 1)
                valores[chave.strip()] = valor.strip()
    valores.update({k: v for k, v in os.environ.items() if k in valores or k.startswith(("NEO4J_", "ELASTIC_"))})
    return valores


class ErroDeArmazenamento(RuntimeError):
    pass


def _requisicao(url, usuario, senha, metodo="GET", corpo=None, tipo="application/json"):
    dados = None
    if corpo is not None:
        dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode("utf-8")
    req = urllib.request.Request(url, data=dados, method=metodo)
    credencial = base64.b64encode(f"{usuario}:{senha}".encode()).decode()
    req.add_header("Authorization", f"Basic {credencial}")
    req.add_header("Content-Type", tipo)
    try:
        with urllib.request.urlopen(req, timeout=30) as resposta:
            return json.loads(resposta.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise ErroDeArmazenamento(f"{metodo} {url}: HTTP {e.code} {e.read().decode('utf-8')[:400]}") from e
    except urllib.error.URLError as e:
        raise ErroDeArmazenamento(f"{metodo} {url}: {e.reason}") from e


class Grafo:
    """Neo4j pela API HTTP de transações."""

    def __init__(self, url=None, usuario="neo4j", senha=None):
        cfg = configuracao()
        self.url = (url or cfg.get("NEO4J_URL") or "http://127.0.0.1:7474").rstrip("/")
        self.usuario = usuario
        self.senha = senha or cfg.get("NEO4J_PASSWORD", "")
        self.consultas = 0

    def cypher(self, consulta, **parametros):
        """Executa uma consulta e devolve as linhas como dicionários."""
        self.consultas += 1
        corpo = {"statements": [{"statement": consulta, "parameters": parametros}]}
        resposta = _requisicao(f"{self.url}/db/neo4j/tx/commit", self.usuario, self.senha, "POST", corpo)
        if resposta.get("errors"):
            raise ErroDeArmazenamento(f"Cypher: {resposta['errors'][0]['message']}")
        resultado = resposta["results"][0]
        return [dict(zip(resultado["columns"], linha["row"])) for linha in resultado["data"]]


class Fatos:
    """Elasticsearch pela API REST."""

    def __init__(self, url=None, usuario="elastic", senha=None):
        cfg = configuracao()
        self.url = (url or cfg.get("ELASTIC_URL") or "http://127.0.0.1:9200").rstrip("/")
        self.usuario = usuario
        self.senha = senha or cfg.get("ELASTIC_PASSWORD", "")
        self.consultas = 0

    def chamar(self, metodo, caminho, corpo=None, tipo="application/json"):
        return _requisicao(f"{self.url}/{caminho.lstrip('/')}", self.usuario, self.senha, metodo, corpo, tipo)

    def buscar(self, indice, corpo):
        self.consultas += 1
        return self.chamar("POST", f"{indice}/_search", corpo)

    def gravar_em_lote(self, indice, documentos, campo_id, sem_campos=()):
        """campo_id: caminho com pontos até o ID, ou função que recebe o documento."""
        linhas = []
        for doc in documentos:
            if callable(campo_id):
                id_ = campo_id(doc)
            else:
                id_ = doc
                for parte in campo_id.split("."):
                    id_ = id_[parte]
            corpo = {k: v for k, v in doc.items() if k not in sem_campos}
            linhas.append(json.dumps({"index": {"_index": indice, "_id": id_}}))
            linhas.append(json.dumps(corpo, ensure_ascii=False))
        corpo = ("\n".join(linhas) + "\n").encode("utf-8")
        resposta = self.chamar("POST", "_bulk?refresh=true", corpo, tipo="application/x-ndjson")
        if resposta.get("errors"):
            primeiro = next(i for i in resposta["items"] if i["index"].get("error"))
            raise ErroDeArmazenamento(f"bulk em {indice}: {primeiro['index']['error']}")
        return len(documentos)
