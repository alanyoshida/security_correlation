"""As três ferramentas centrais do agente.

  resolver_observavel  transforma o valor de um alerta em entidades do grafo
  percorrer            executa um padrão de investigação no grafo e devolve IDs
  buscar_fatos         busca no Elasticsearch os fatos ligados a esses IDs

Nenhuma delas conhece um cenário específico: o que percorrer e o que buscar
vem do padrão em ontologia/padroes/.
"""
from ontology import validate as validar

VALIDA_EM = "r.desde <= $quando AND (r.ate IS NULL OR r.ate > $quando)"


def visivel(var="r"):
    """Filtro único dos dados em teste: uma aresta marcada em_teste só aparece para a proposta dela."""
    return f"({var}.estado IS NULL OR {var}.proposta = $proposta)"


def valida(var="r"):
    return VALIDA_EM.replace("r.", f"{var}.") + f" AND {visivel(var)}"
ORDEM_DE_SEVERIDADE = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def resolver_observavel(grafo, tipo, valor, quando=None, escopo=None, rede=None, proposta=None):
    """Resolve um observável por ID exato (primeiro degrau da escada de correlação).

    Para EnderecoRede devolve os recursos que tinham o IP no horário dado, cada
    um com o endereço (rede/valor) por onde foi encontrado. Pode haver mais de um:
    IPs privados se repetem entre redes. "escopo" (nome ou id da conta ou projeto)
    e "rede" restringem a busca. Para os outros tipos devolve a própria entidade.
    """
    if tipo != "EnderecoRede":
        linhas = grafo.cypher(f"MATCH (n:`{tipo}` {{id: $valor}}) RETURN n", valor=valor)
        return [{"id": l["n"]["id"], "tipo": l["n"]["tipo"], "nome": l["n"].get("nome"),
                 "metodo": "id_exato"} for l in linhas]
    if not quando:
        raise ValueError("um endereço de rede só pode ser resolvido com um horário")
    linhas = grafo.cypher(
        "MATCH (rec:Recurso)-[r:TEM_ENDERECO]->(e:EnderecoRede {valor: $valor}) "
        f"WHERE {valida()} AND ($rede IS NULL OR e.rede = $rede) "
        "OPTIONAL MATCH (rec)-[:ESTA_EM]->(esc:Escopo) "
        "WITH rec, r, e, esc WHERE $escopo IS NULL OR esc.nome = $escopo OR esc.id = $escopo "
        "RETURN rec, properties(r) AS vinculo, e.id AS endereco, e.rede AS rede, esc ORDER BY rec.id",
        valor=valor, quando=quando, escopo=escopo, rede=rede, proposta=proposta)
    return [{
        "id": l["rec"]["id"], "tipo": l["rec"]["tipo"], "nome": l["rec"].get("nome"),
        "escopo": (l["esc"] or {}).get("nome"), "cloud": l["rec"].get("cloud_provider"),
        "endereco": l["endereco"], "rede": l["rede"], "vinculo": l["vinculo"], "metodo": "id_exato",
    } for l in linhas]


def percorrer(grafo, padrao, inicio, quando, fixar=None, proposta=None):
    """Executa os saltos de um padrão a partir das entidades em "inicio".

    quando: só valem as relações vigentes nesse instante.
    fixar:  {id do salto: [ids]} restringe o resultado de um salto, para quando
            o chamador já desambiguou (por exemplo, o recurso dono de um IP).
    proposta: ID de uma proposta em teste cujas arestas devem ser enxergadas.
            Sem ela, arestas em teste são ignoradas.

    Devolve {id do salto: [{"de", "no", "aresta", "profundidade"}]}.
    """
    fixar = fixar or {}
    chegada = {"inicio": list(inicio)}
    resultado = {}
    for salto in padrao["saltos"]:
        origens = []
        for origem in validar.lista(salto["a_partir_de"]):
            origens += chegada[origem]
        origens = sorted(set(origens))
        partida, destino = validar.lados(salto)
        inverso = salto.get("sentido", "direto") == "inverso"
        ate = int(salto.get("ate", 1))
        rel = f"`{salto['relacao']}`"
        if ate > 1:
            seta = f"<-[rs:{rel}*1..{ate}]-" if inverso else f"-[rs:{rel}*1..{ate}]->"
            filtro = f"all(r IN rs WHERE {valida()})"
            retorno = "properties(last(rs)) AS aresta, size(rs) AS profundidade"
        else:
            seta = f"<-[r:{rel}]-" if inverso else f"-[r:{rel}]->"
            filtro = valida()
            retorno = "properties(r) AS aresta, 1 AS profundidade"
        linhas = grafo.cypher(
            f"MATCH (a:`{partida}`){seta}(b:`{destino}`) "
            f"WHERE a.id IN $origens AND {filtro} "
            f"RETURN DISTINCT a.id AS de, b AS no, {retorno} ORDER BY profundidade, b.id",
            origens=origens, quando=quando, proposta=proposta) if origens else []
        if salto["id"] in fixar:
            linhas = [l for l in linhas if l["no"]["id"] in fixar[salto["id"]]]
        resultado[salto["id"]] = linhas
        chegada[salto["id"]] = sorted({l["no"]["id"] for l in linhas})
    return resultado


def filtro_de_teste(fatos, indice, proposta):
    """Filtros do Elasticsearch para dados em teste: sem proposta, nenhum; com ela, só os dela,
    e os originais que ela substitui ficam de fora."""
    sem_teste = {"bool": {"must_not": {"exists": {"field": "contexto.estado_carga"}}}}
    if not proposta:
        return [sem_teste], []
    resp = fatos.buscar(indice, {"size": 10000, "_source": ["contexto.original"],
                                 "query": {"term": {"contexto.proposta": proposta}}})
    substituidos = sorted({h["_source"]["contexto"]["original"] for h in resp["hits"]["hits"]
                           if h["_source"].get("contexto", {}).get("original")})
    deles = {"term": {"contexto.proposta": proposta}}
    filtros = [{"bool": {"should": [sem_teste, deles], "minimum_should_match": 1}}]
    excluir = [{"bool": {"must": [sem_teste, {"ids": {"values": substituidos}}]}}] if substituidos else []
    return filtros, excluir


def buscar_fatos(fatos, onto, padrao, travessia, apenas_abertos=True, limite=200, proposta=None):
    """Busca os fatos ligados aos IDs encontrados na travessia.

    O Elasticsearch só recebe filtros por ID: a correlação já aconteceu no grafo.
    Fatos em teste só aparecem com o ID da proposta deles.
    Devolve {id do fato: [documentos]}, achados ordenados por severidade.
    """
    tipos = onto["tipos"]
    resultado = {}
    for fato in padrao.get("fatos") or []:
        ids = sorted({l["no"]["id"] for l in travessia.get(fato["alvo"], [])})
        if not ids:
            resultado[fato["id"]] = []
            continue
        raiz = validar.ancestrais(tipos, fato["de"])[-1]
        subtipos = [t for t in tipos if fato["de"] in validar.ancestrais(tipos, t)]
        teste, excluir = filtro_de_teste(fatos, tipos[raiz]["indice"], proposta)
        filtros = [{"terms": {"contexto.alvo.id": ids}}, {"terms": {"contexto.tipo": subtipos}}, *teste]
        if apenas_abertos and raiz == "Achado":
            filtros.append({"term": {"contexto.estado": "aberto"}})
        resposta = fatos.buscar(tipos[raiz]["indice"], {
            "size": limite, "query": {"bool": {"filter": filtros, "must_not": excluir}},
            "sort": [{"@timestamp": "desc"}, {"contexto.id": "asc"}],
        })
        docs = [h["_source"] for h in resposta["hits"]["hits"]]
        if raiz == "Achado":
            docs.sort(key=lambda d: (ORDEM_DE_SEVERIDADE.get(d["vulnerability"]["severity"], 9),
                                     d["contexto"]["id"]))
        resultado[fato["id"]] = docs
    return resultado
