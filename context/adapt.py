"""Aplica um adaptador declarativo (ontology/adapters/*.yaml) a documentos brutos.

Não há código por fonte: o adaptador diz que campo traz cada entidade, com que
normalização, como montar o fato canônico e que pares de entidades viram arestas.
"""
from ontology import normalizations as normalizacoes, validate as validar


def pegar(doc, caminho):
    """Valor de um campo por caminho com pontos ("asset.cloud.instance_id"), ou None."""
    if caminho in doc:
        return doc[caminho]
    atual = doc
    for parte in caminho.split("."):
        if not isinstance(atual, dict) or parte not in atual:
            return None
        atual = atual[parte]
    return atual


def por_valor(doc, caminho, valor):
    partes = caminho.split(".")
    for parte in partes[:-1]:
        doc = doc.setdefault(parte, {})
    doc[partes[-1]] = valor


class IndiceDeEntidades:
    """Entidades do grafo indexadas por cada função de chave da lista fechada."""

    def __init__(self, nos, tipos):
        self.tipos = tipos
        self.nos = {n["id"]: n for n in nos}
        self.linhagem = {n["id"]: set(validar.ancestrais(tipos, n["tipo"])) for n in nos if n["tipo"] in tipos}
        self.por_chave = {c: {} for c in normalizacoes.CHAVE}
        for n in nos:
            for nome, funcao in normalizacoes.CHAVE.items():
                chave = funcao(n)
                if chave:
                    self.por_chave[nome].setdefault(chave, set()).add(n["id"])

    @classmethod
    def de_arquivo(cls, nos, tipos):
        """A partir de nós no formato de grafo.json ({id, tipo, props})."""
        return cls([{"id": n["id"], "tipo": n["tipo"], "nome": (n.get("props") or {}).get("nome")}
                    for n in nos], tipos)

    @classmethod
    def do_grafo(cls, grafo, tipos):
        linhas = grafo.cypher("MATCH (n:Entidade) RETURN n.id AS id, n.tipo AS tipo, n.nome AS nome")
        return cls(linhas, tipos)

    def candidatos(self, bruto, valor, chave, tipo=None):
        """IDs das entidades cujo chave(entidade) é igual a valor(bruto), do tipo ou de subtipos."""
        v = normalizacoes.aplicar_valor(valor, bruto)
        if v is None:
            return []
        ids = self.por_chave[chave].get(v, ())
        if tipo:
            ids = [i for i in ids if tipo in self.linhagem.get(i, ())]
        return sorted(ids)


def resolver_entidades(ad, doc, indice):
    """{nome local: id} das entidades que casam com exatamente uma entidade, e as falhas."""
    resolvidas, falhas = {}, []
    for local, ent in (ad.get("entidades") or {}).items():
        bruto = pegar(doc, ent["campo"])
        if bruto is None or isinstance(bruto, (dict, list)):
            continue
        norm = ent["normalizacao"]
        ids = indice.candidatos(bruto, norm["valor"], norm["chave"], ent["tipo"])
        if len(ids) == 1:
            resolvidas[local] = ids[0]
        else:
            falhas.append((ent["campo"], "ambiguo" if ids else "sem_correspondencia", str(bruto)))
    return resolvidas, falhas


def montar_fato(ad, doc, resolvidas, indice):
    fato = ad["fato"]
    saida = {}
    for destino, origem in (fato.get("campos") or {}).items():
        if isinstance(origem, dict):
            bruto = pegar(doc, origem["campo"])
            valor = (origem.get("valores") or {}).get(bruto, bruto) if bruto is not None else None
        else:
            valor = pegar(doc, origem)
        if valor is not None:
            por_valor(saida, destino, valor)
    for destino, valor in (fato.get("fixos") or {}).items():
        por_valor(saida, destino, valor)
    por_valor(saida, "contexto.id", pegar(doc, fato["id"]))
    por_valor(saida, "contexto.tipo", fato["tipo"])
    por_valor(saida, "contexto.fonte", ad["fonte"])
    for local in validar.lista(fato.get("alvo")):
        if local in resolvidas:
            no = indice.nos[resolvidas[local]]
            por_valor(saida, "contexto.alvo", {"id": no["id"], "tipo": no["tipo"], "nome": no.get("nome")})
            break
    return saida


def aplicar(ad, docs, indice, versao, marca=None):
    """Aplica o adaptador aos documentos brutos.

    marca: propriedades extras para as arestas e os fatos (usada para dados em teste).
    Devolve (fatos, arestas, pendencias). As pendências agrupam por campo e motivo
    os valores que não casaram com uma entidade só.
    """
    marca = marca or {}
    fatos, arestas, pendencias = [], {}, {}
    for doc in docs:
        resolvidas, falhas = resolver_entidades(ad, doc, indice)
        for campo, motivo, valor in falhas:
            pendencias.setdefault(f"{ad['fonte']}:{campo}:{motivo}", set()).add(valor)
        if ad.get("fato"):
            fato = montar_fato(ad, doc, resolvidas, indice)
            if marca:
                fato["contexto"].update({k: v for k, v in marca.items() if k in ("estado_carga", "proposta")})
            fatos.append(fato)
        for regra in ad.get("relacoes") or []:
            if regra["de"] not in resolvidas or regra["para"] not in resolvidas:
                continue
            chave = (resolvidas[regra["de"]], regra["rel"], resolvidas[regra["para"]])
            desde = pegar(doc, regra.get("desde") or "@timestamp") or pegar(doc, "@timestamp")
            props = {"fonte": ad["fonte"], "desde": desde, "ate": None, "regra": regra["id"],
                     "proposta": regra.get("proposta"), "ontologia_versao": versao,
                     **{k: v for k, v in marca.items() if k in ("estado", "proposta")}}
            atual = arestas.get(chave)
            if atual is None or (desde and (atual["props"]["desde"] or "") > desde):
                arestas[chave] = {"de": chave[0], "rel": chave[1], "para": chave[2], "props": props}
    return fatos, list(arestas.values()), {k: sorted(v) for k, v in sorted(pendencias.items())}
