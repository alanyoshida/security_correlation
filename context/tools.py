"""The agent's three core tools.

  resolve_observable  turns the value of an alert into graph entities
  traverse            runs an investigation pattern on the graph and returns IDs
  search_facts        searches Elasticsearch for the facts linked to those IDs

None of them knows a specific scenario: what to traverse and what to search
comes from the pattern in ontology/patterns/.
"""
from ontology import validate

VALID_AT = "r.desde <= $quando AND (r.ate IS NULL OR r.ate > $quando)"


def visible(var="r"):
    """Single filter for data under trial: an edge marked em_teste only shows up for its proposal."""
    return f"({var}.estado IS NULL OR {var}.proposta = $proposta)"


def valid(var="r"):
    return VALID_AT.replace("r.", f"{var}.") + f" AND {visible(var)}"
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def resolve_observable(graph, type_, value, at=None, scope=None, network=None, proposal=None):
    """Resolves an observable by exact ID (first step of the correlation ladder).

    For EnderecoRede returns the resources that had the IP at the given time,
    each with the address (network/value) it was found through. There may be
    more than one: private IPs repeat across networks. "scope" (name or id of
    the account or project) and "network" narrow the search. For the other
    types returns the entity itself.
    """
    if type_ != "EnderecoRede":
        rows = graph.cypher(f"MATCH (n:`{type_}` {{id: $valor}}) RETURN n", valor=value)
        return [{"id": l["n"]["id"], "tipo": l["n"]["tipo"], "nome": l["n"].get("nome"),
                 "metodo": "id_exato"} for l in rows]
    if not at:
        raise ValueError("a network address can only be resolved with a time")
    rows = graph.cypher(
        "MATCH (rec:Recurso)-[r:TEM_ENDERECO]->(e:EnderecoRede {valor: $valor}) "
        f"WHERE {valid()} AND ($rede IS NULL OR e.rede = $rede) "
        "OPTIONAL MATCH (rec)-[:ESTA_EM]->(esc:Escopo) "
        "WITH rec, r, e, esc WHERE $escopo IS NULL OR esc.nome = $escopo OR esc.id = $escopo "
        "RETURN rec, properties(r) AS vinculo, e.id AS endereco, e.rede AS rede, esc ORDER BY rec.id",
        valor=value, quando=at, escopo=scope, rede=network, proposta=proposal)
    return [{
        "id": l["rec"]["id"], "tipo": l["rec"]["tipo"], "nome": l["rec"].get("nome"),
        "escopo": (l["esc"] or {}).get("nome"), "cloud": l["rec"].get("cloud_provider"),
        "endereco": l["endereco"], "rede": l["rede"], "vinculo": l["vinculo"], "metodo": "id_exato",
    } for l in rows]


def traverse(graph, pattern, start, at, pin=None, proposal=None):
    """Runs the hops of a pattern from the entities in "start".

    at:       only the relationships in force at that instant count.
    pin:      {hop id: [ids]} restricts the result of a hop, for when the
              caller has already disambiguated (for example, the resource that owns an IP).
    proposal: ID of a proposal under trial whose edges must be visible.
              Without it, edges under trial are ignored.

    Returns {hop id: [{"de", "no", "aresta", "profundidade"}]}.
    """
    pin = pin or {}
    arrival = {"inicio": list(start)}
    result = {}
    for hop in pattern["saltos"]:
        origins = []
        for origin in validate.as_list(hop["a_partir_de"]):
            origins += arrival[origin]
        origins = sorted(set(origins))
        departure, destination = validate.sides(hop)
        inverse = hop.get("sentido", "direto") == "inverso"
        up_to = int(hop.get("ate", 1))
        rel = f"`{hop['relacao']}`"
        if up_to > 1:
            arrow = f"<-[rs:{rel}*1..{up_to}]-" if inverse else f"-[rs:{rel}*1..{up_to}]->"
            condition = f"all(r IN rs WHERE {valid()})"
            returned = "properties(last(rs)) AS aresta, size(rs) AS profundidade"
        else:
            arrow = f"<-[r:{rel}]-" if inverse else f"-[r:{rel}]->"
            condition = valid()
            returned = "properties(r) AS aresta, 1 AS profundidade"
        rows = graph.cypher(
            f"MATCH (a:`{departure}`){arrow}(b:`{destination}`) "
            f"WHERE a.id IN $origens AND {condition} "
            f"RETURN DISTINCT a.id AS de, b AS no, {returned} ORDER BY profundidade, b.id",
            origens=origins, quando=at, proposta=proposal) if origins else []
        if hop["id"] in pin:
            rows = [l for l in rows if l["no"]["id"] in pin[hop["id"]]]
        result[hop["id"]] = rows
        arrival[hop["id"]] = sorted({l["no"]["id"] for l in rows})
    return result


def trial_filter(facts, index, proposal):
    """Elasticsearch filters for data under trial: without a proposal, none; with one, only its
    own, and the originals it replaces are left out."""
    no_trial = {"bool": {"must_not": {"exists": {"field": "contexto.estado_carga"}}}}
    if not proposal:
        return [no_trial], []
    resp = facts.search(index, {"size": 10000, "_source": ["contexto.original"],
                                "query": {"term": {"contexto.proposta": proposal}}})
    replaced = sorted({h["_source"]["contexto"]["original"] for h in resp["hits"]["hits"]
                       if h["_source"].get("contexto", {}).get("original")})
    its_own = {"term": {"contexto.proposta": proposal}}
    filters = [{"bool": {"should": [no_trial, its_own], "minimum_should_match": 1}}]
    exclude = [{"bool": {"must": [no_trial, {"ids": {"values": replaced}}]}}] if replaced else []
    return filters, exclude


def search_facts(facts, onto, pattern, traversal, only_open=True, limit=200, proposal=None):
    """Searches the facts linked to the IDs found in the traversal.

    Elasticsearch only receives filters by ID: the correlation already happened in the graph.
    Facts under trial only show up with the ID of their proposal.
    Returns {fact id: [documents]}, findings sorted by severity.
    """
    types = onto["tipos"]
    result = {}
    for fact in pattern.get("fatos") or []:
        ids = sorted({l["no"]["id"] for l in traversal.get(fact["alvo"], [])})
        if not ids:
            result[fact["id"]] = []
            continue
        root = validate.ancestors(types, fact["de"])[-1]
        subtypes = [t for t in types if fact["de"] in validate.ancestors(types, t)]
        trial, exclude = trial_filter(facts, types[root]["indice"], proposal)
        filters = [{"terms": {"contexto.alvo.id": ids}}, {"terms": {"contexto.tipo": subtypes}}, *trial]
        if only_open and root == "Achado":
            filters.append({"term": {"contexto.estado": "aberto"}})
        response = facts.search(types[root]["indice"], {
            "size": limit, "query": {"bool": {"filter": filters, "must_not": exclude}},
            "sort": [{"@timestamp": "desc"}, {"contexto.id": "asc"}],
        })
        docs = [h["_source"] for h in response["hits"]["hits"]]
        if root == "Achado":
            docs.sort(key=lambda d: (SEVERITY_ORDER.get(d["vulnerability"]["severity"], 9),
                                     d["contexto"]["id"]))
        result[fact["id"]] = docs
    return result
