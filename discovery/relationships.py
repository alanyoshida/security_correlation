"""Propõe ligações entre entidades que aparecem juntas nos documentos de uma fonte.

Os candidatos são pares de entidades do mesmo documento: as do adaptador e as de
propostas de mapeamento pendentes. Se a ontologia já tem uma relação que aceita os
tipos do par, a proposta é só a regra do adaptador; se não tem, é uma relação nova.
"""
from collections import defaultdict

from context.adapt import pegar
from ontology import validate as validar


def ancestral_comum(tipos, observados):
    """O ancestral comum mais específico de um conjunto de tipos."""
    observados = sorted(observados)
    comuns = set(validar.ancestrais(tipos, observados[0]))
    for t in observados[1:]:
        comuns &= set(validar.ancestrais(tipos, t))
    for t in validar.ancestrais(tipos, observados[0]):
        if t in comuns:
            return t
    return None


def aceita(tipos, observados, permitidos):
    """Todo tipo observado é um dos permitidos ou descende de um deles."""
    return all(any(p in validar.ancestrais(tipos, t) for p in permitidos) for t in observados)


def entidades_da_fonte(adaptador, mapeamentos):
    """[(nome local, campo, tipo, normalização, proposta)] na ordem de declaração."""
    saida = []
    for local, ent in ((adaptador or {}).get("entidades") or {}).items():
        saida.append((local, ent["campo"], ent["tipo"], ent["normalizacao"], None))
    for m in mapeamentos:
        saida.append((m["local"], m["campo"], m["tipo"], {"valor": m["valor"], "chave": m["chave"]}, m["id"]))
    return saida


def cardinalidade(pares):
    por_origem, por_destino = defaultdict(set), defaultdict(set)
    for a, b in pares:
        por_origem[a].add(b)
        por_destino[b].add(a)
    return {
        "destinos_por_origem": {"max": max(len(v) for v in por_origem.values()),
                                "media": round(sum(len(v) for v in por_origem.values()) / len(por_origem), 2)},
        "origens_por_destino": {"max": max(len(v) for v in por_destino.values()),
                                "media": round(sum(len(v) for v in por_destino.values()) / len(por_destino), 2)},
    }


def rotulo(c):
    muitos_origem = c["origens_por_destino"]["max"] > 1
    muitos_destino = c["destinos_por_origem"]["max"] > 1
    return {(False, False): "um_para_um", (True, False): "muitos_para_um",
            (False, True): "um_para_muitos", (True, True): "muitos_para_muitos"}[(muitos_origem, muitos_destino)]


def uso_das_relacoes(grafo):
    """{relação: {(tipo de, tipo para)}} das arestas definitivas do grafo."""
    uso = {}
    for l in grafo.cypher("MATCH (a:Entidade)-[r]->(b:Entidade) WHERE r.estado IS NULL "
                          "RETURN DISTINCT type(r) AS rel, a.tipo AS de, b.tipo AS para"):
        uso.setdefault(l["rel"], set()).add((l["de"], l["para"]))
    return uso


def usada_entre(uso, rel, obs_de, obs_para):
    """A relação já liga algum dos tipos observados, ou ainda não tem nenhuma aresta."""
    pares = uso.get(rel)
    return not pares or any((a, b) in pares for a in obs_de for b in obs_para)


def candidatos(fonte, adaptador, mapeamentos, docs, indice, onto, limites, uso=None):
    """Pares de entidades com suporte, sentido, tipos observados e a relação existente, se houver.

    Uma relação existente só é escolhida se os lados aceitam os tipos observados e o
    grafo já a usa entre esses tipos (ou ainda não a usa). Só a compatibilidade de
    tipos não basta: ACESSA (Identidade -> Recurso) aceitaria "identidade -> a
    computação que a usa", que é outra coisa."""
    uso = uso or {}
    tipos = onto["tipos"]
    entidades = entidades_da_fonte(adaptador, mapeamentos)
    cobertos = {frozenset((r["de"], r["para"])) for r in (adaptador or {}).get("relacoes") or []}
    resolvidos = []
    for doc in docs:
        r = {}
        for local, campo, tipo, norm, _ in entidades:
            bruto = pegar(doc, campo)
            if bruto is None or isinstance(bruto, (dict, list)):
                continue
            ids = indice.candidatos(bruto, norm["valor"], norm["chave"], tipo)
            if len(ids) == 1:
                r[local] = ids[0]
        resolvidos.append(r)

    saida, descartados = [], []
    for i, (la, ca, _, _, pa) in enumerate(entidades):
        for lb, cb, _, _, pb in entidades[i + 1:]:
            if frozenset((la, lb)) in cobertos:
                continue
            pares = [(r[la], r[lb]) for r in resolvidos if la in r and lb in r]
            if len(pares) < limites["suporte_min"]:
                descartados.append({"fonte": fonte, "par": [ca, cb], "motivo": "suporte", "suporte": len(pares)})
                continue
            c = cardinalidade(pares)
            # Sentido pela cardinalidade: de muitos para um. Empate: ordem de declaração.
            if rotulo(c) == "um_para_muitos":
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                pares = [(b, a) for a, b in pares]
                c = cardinalidade(pares)
            distintos = sorted(set(pares))
            obs_de = sorted({indice.nos[a]["tipo"] for a, _ in distintos})
            obs_para = sorted({indice.nos[b]["tipo"] for _, b in distintos})
            existente = None
            for rel in onto["relacoes"]:
                if rel.get("armazenamento") == "fatos":
                    continue
                if (aceita(tipos, obs_de, rel["de"]) and aceita(tipos, obs_para, rel["para"])
                        and usada_entre(uso, rel["nome"], obs_de, obs_para)):
                    existente = (rel["nome"], False)
                    break
                if (aceita(tipos, obs_para, rel["de"]) and aceita(tipos, obs_de, rel["para"])
                        and usada_entre(uso, rel["nome"], obs_para, obs_de)):
                    existente = (rel["nome"], True)
                    break
            if existente and existente[1]:
                (la, ca, pa), (lb, cb, pb) = (lb, cb, pb), (la, ca, pa)
                distintos = sorted((b, a) for a, b in distintos)
                obs_de, obs_para = obs_para, obs_de
                c = cardinalidade(distintos)
            saida.append({
                "fonte": fonte, "de": {"local": la, "campo": ca, "proposta": pa},
                "para": {"local": lb, "campo": cb, "proposta": pb},
                "suporte": len(pares), "pares": distintos,
                "tipos_observados": {"de": obs_de, "para": obs_para},
                "tipo_de": ancestral_comum(tipos, obs_de), "tipo_para": ancestral_comum(tipos, obs_para),
                "cardinalidade": {**c, "rotulo": rotulo(c)},
                "relacao_existente": existente[0] if existente else None,
            })
    return saida, descartados


def sobreposicao(grafo, rel, pares):
    """Quantos dos pares já têm a aresta no grafo, e de quais fontes."""
    if not pares:
        return {"existentes": 0, "fontes": []}
    linhas = grafo.cypher(
        f"UNWIND $pares AS p MATCH (a:Entidade {{id: p[0]}})-[r:`{rel}`]->(b:Entidade {{id: p[1]}}) "
        "WHERE r.estado IS NULL RETURN count(DISTINCT p) AS n, collect(DISTINCT r.fonte) AS fontes",
        pares=[list(p) for p in pares])
    return {"existentes": linhas[0]["n"], "fontes": sorted(f for f in linhas[0]["fontes"] if f)}
