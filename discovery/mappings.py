"""Decide, para cada campo de uma fonte, se ele identifica entidades de um tipo existente.

Para cada combinação de normalização (valor, chave) e cada tipo do grafo, mede a
parcela dos valores distintos que casam com alguma entidade do tipo (taxa) e com
exatamente uma (taxa_unica). Nunca propõe tipo novo.
"""
from ontology import normalizations as normalizacoes, validate as validar

# Classificações possíveis de um campo.
PROPOSTA, FRACO, AMBIGUO, VALORES_AMBIGUOS, SEM_CASAMENTO, CARDINALIDADE, JA_MAPEADO = (
    "proposta", "fraco", "ambiguo", "valores_ambiguos", "sem_casamento", "cardinalidade", "ja_mapeado")


def tipos_do_grafo(tipos):
    return sorted(t for t in tipos if (tipos[validar.ancestrais(tipos, t)[-1]] or {}).get("armazenamento") == "grafo")


def medir(valores, indice, tipos_candidatos):
    """{tipo: medida da melhor combinação} com taxa, taxa_unica, normalização, acertos e falhas."""
    por_combinacao = {}
    for valor, chave in normalizacoes.COMBINACOES:
        casados = {}
        for v in valores:
            ids = indice.candidatos(v, valor, chave)
            if ids:
                casados[v] = ids
        por_combinacao[(valor, chave)] = casados
    melhores = {}
    total = len(valores) or 1
    for tipo in tipos_candidatos:
        melhor = None
        for ordem, (valor, chave) in enumerate(normalizacoes.COMBINACOES):
            do_tipo = {v: [i for i in ids if tipo in indice.linhagem.get(i, ())]
                       for v, ids in por_combinacao[(valor, chave)].items()}
            do_tipo = {v: ids for v, ids in do_tipo.items() if ids}
            unicos = {v: ids[0] for v, ids in do_tipo.items() if len(ids) == 1}
            medida = {
                "tipo": tipo, "valor": valor, "chave": chave,
                "taxa": round(len(do_tipo) / total, 3), "taxa_unica": round(len(unicos) / total, 3),
                "acertos": unicos, "ambiguos": sorted(v for v, ids in do_tipo.items() if len(ids) > 1),
                "falhas": sorted(v for v in valores if v not in do_tipo),
            }
            chave_de_ordem = (medida["taxa"], medida["taxa_unica"], -ordem)
            if melhor is None or chave_de_ordem > melhor[0]:
                melhor = (chave_de_ordem, medida)
        if melhor and melhor[1]["taxa"] > 0:
            melhores[tipo] = melhor[1]
    return melhores


def representantes(passam, tipos):
    """Tipos que passam, sem os ancestrais que um tipo mais específico já cobre com taxa igual ou maior."""
    def coberto(m):
        return any(o is not m and m["tipo"] in validar.ancestrais(tipos, o["tipo"]) and o["taxa"] >= m["taxa"]
                   for o in passam)
    return sorted(m["tipo"] for m in passam if not coberto(m))


def classificar(perfil, indice, tipos, limites, ja_mapeados=()):
    """Classificação do campo e, quando houver, a medida escolhida."""
    resultado = {"campo": perfil["campo"], "distintos": perfil["distintos"], "forma": perfil["forma"]}
    if perfil["campo"] in ja_mapeados:
        return {**resultado, "classe": JA_MAPEADO}
    razao = perfil["distintos"] / perfil["documentos"] if perfil["documentos"] else 0
    if perfil["distintos"] < limites["min_distintos"] or razao < limites["min_razao_distintos"]:
        return {**resultado, "classe": CARDINALIDADE,
                "motivo": f"{perfil['distintos']} valores distintos em {perfil['documentos']} documentos"}
    medidas = medir(perfil["valores"], indice, tipos_do_grafo(tipos))
    resultado["taxas"] = {t: m["taxa"] for t, m in sorted(medidas.items(), key=lambda x: (-x[1]["taxa"], x[0]))[:6]}
    passam = [m for m in medidas.values() if m["taxa"] >= limites["taxa_proposta"]]
    if not passam:
        melhor = max(medidas.values(), key=lambda m: (m["taxa"], m["tipo"]), default=None)
        if melhor and melhor["taxa"] >= limites["taxa_fraca"]:
            return {**resultado, "classe": FRACO, "medida": melhor}
        return {**resultado, "classe": SEM_CASAMENTO}
    # Tipos que passam e não são da mesma linhagem: o campo é ambíguo, nada é escolhido.
    if any(not validar.mesma_linhagem(tipos, a["tipo"], b["tipo"]) for a in passam for b in passam):
        return {**resultado, "classe": AMBIGUO, "tipos": representantes(passam, tipos)}
    # Mesma linhagem: a maior taxa; no empate, o tipo mais específico.
    escolhida = max(passam, key=lambda m: (m["taxa"], m["taxa_unica"], len(validar.ancestrais(tipos, m["tipo"]))))
    if escolhida["taxa_unica"] < limites["taxa_proposta"]:
        return {**resultado, "classe": VALORES_AMBIGUOS, "medida": escolhida}
    return {**resultado, "classe": PROPOSTA, "medida": escolhida}
