"""Resolução de atributos herdáveis (dono, BU) em cascata.

Procura do mais específico para o mais geral: o próprio recurso, o escopo em
que ele está, os agrupadores acima e a organização. Cada atributo é resolvido
separadamente e guarda de qual nível veio. Função pura, sem acesso a banco.
"""

ATRIBUTOS = ("bu", "dono")


def resolver(recursos, escopos, planilha, atributos=ATRIBUTOS):
    """Resolve os atributos de cada recurso.

    recursos: [{"id", "nome", "escopo"}]         "escopo" é o id do escopo do recurso
    escopos:  {id: {"nome", "nivel", "pai"}}      "nivel" é escopo, agrupador ou organizacao
    planilha: [{"tipo_alvo", "escopo", "nome", <atributos>, "atualizado_em"}]
              "escopo" e "nome" são nomes, como na planilha

    Devolve (resolvidos, pendencias):
      resolvidos = {id do recurso: {atributo: {"valor", "nivel_de_origem", "atualizado_em"}}}
      pendencias = {"linhas_sem_correspondencia": [...], "sem_<atributo>": [ids]}
    """
    escopo_por_nome = {e["nome"]: id_ for id_, e in escopos.items()}
    recursos_por_chave = {(r["escopo"], r["nome"]): r["id"] for r in recursos}

    diretos, por_escopo, sem_correspondencia = {}, {}, []
    for linha in planilha:
        escopo_id = escopo_por_nome.get(linha.get("escopo"))
        if escopo_id is None:
            sem_correspondencia.append({**linha, "motivo": "escopo desconhecido"})
        elif linha.get("tipo_alvo") == "recurso":
            recurso_id = recursos_por_chave.get((escopo_id, linha.get("nome")))
            if recurso_id is None:
                sem_correspondencia.append({**linha, "motivo": "recurso não encontrado no escopo"})
            else:
                diretos[recurso_id] = linha
        else:
            por_escopo[escopo_id] = linha

    def cadeia(escopo_id):
        vistos = []
        while escopo_id and escopo_id not in vistos:
            vistos.append(escopo_id)
            escopo_id = escopos[escopo_id].get("pai")
        return vistos

    resolvidos = {}
    pendencias = {"linhas_sem_correspondencia": sem_correspondencia}
    pendencias.update({f"sem_{a}": [] for a in atributos})
    for recurso in recursos:
        candidatos = []
        if recurso["id"] in diretos:
            candidatos.append(("direto", diretos[recurso["id"]]))
        for escopo_id in cadeia(recurso["escopo"]):
            if escopo_id in por_escopo:
                candidatos.append((escopos[escopo_id]["nivel"], por_escopo[escopo_id]))
        resultado = {}
        for atributo in atributos:
            for nivel, linha in candidatos:
                if linha.get(atributo):
                    resultado[atributo] = {
                        "valor": linha[atributo],
                        "nivel_de_origem": nivel,
                        "atualizado_em": linha.get("atualizado_em"),
                    }
                    break
            else:
                pendencias[f"sem_{atributo}"].append(recurso["id"])
        resolvidos[recurso["id"]] = resultado
    return resolvidos, pendencias


def derivar_por_execucao(resolvidos, executa, construida_de, atributos=ATRIBUTOS):
    """Atributos de imagens e repositórios, herdados dos recursos que executam o código.

    O código não tem lugar na hierarquia de escopos, então herda de quem o
    executa (nível "execucao"). Se recursos com valores diferentes executam o
    mesmo código, todos os valores são mantidos: um achado nesse código afeta
    todas essas BUs.

    resolvidos:    saída de resolver(), por id de recurso
    executa:       [(id do recurso, id da imagem)]
    construida_de: [(id da imagem, id do repositório)]

    Devolve (derivados, pendencias):
      derivados  = {id: {atributo: {"valores", "nivel_de_origem", "origem", "atualizado_em"}}}
      pendencias = {"codigo_sem_<atributo>": [ids]}
    """
    executores = {}
    for recurso, imagem in executa:
        executores.setdefault(imagem, set()).add(recurso)
    for imagem, repo in construida_de:
        executores.setdefault(imagem, set())
        executores.setdefault(repo, set()).update(executores[imagem])

    derivados = {}
    pendencias = {f"codigo_sem_{a}": [] for a in atributos}
    for entidade in sorted(executores):
        resultado = {}
        for atributo in atributos:
            com_valor = sorted(r for r in executores[entidade] if atributo in resolvidos.get(r, {}))
            if not com_valor:
                pendencias[f"codigo_sem_{atributo}"].append(entidade)
                continue
            fontes = [resolvidos[r][atributo] for r in com_valor]
            resultado[atributo] = {
                "valores": sorted({f["valor"] for f in fontes}),
                "nivel_de_origem": "execucao",
                "origem": com_valor,
                "atualizado_em": max(f["atualizado_em"] or "" for f in fontes) or None,
            }
        derivados[entidade] = resultado
    return derivados, pendencias


def valores(entrada):
    """Os valores de um atributo resolvido, direto ou derivado, sempre como lista."""
    return entrada.get("valores") or [entrada["valor"]]


def resumo_por_nivel(resolvidos, atributo):
    """Quantos recursos tiveram o atributo resolvido em cada nível."""
    contagem = {}
    for resultado in resolvidos.values():
        nivel = resultado.get(atributo, {}).get("nivel_de_origem", "sem_resposta")
        contagem[nivel] = contagem.get(nivel, 0) + 1
    return contagem
