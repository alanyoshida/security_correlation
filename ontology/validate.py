#!/usr/bin/env python3
"""Valida a ontologia, os padrões de investigação e os adaptadores de fonte.

Verifica que os tipos e relações são coerentes, que cada salto de cada padrão
em padroes/ corresponde a uma relação declarada, parte de um salto anterior e
encadeia tipos compatíveis, e que cada adaptador em adaptadores/ só usa tipos,
relações e normalizações conhecidos.

Todas as funções aceitam o diretório da ontologia; o padrão é este diretório.

Uso: python3 ontology/validate.py [diretório]
"""
import sys
from pathlib import Path

import yaml

try:
    from ontology import normalizations as normalizacoes
except ImportError:  # executado como script: python3 ontology/validate.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from ontology import normalizations as normalizacoes

RAIZ = Path(__file__).resolve().parent


def _dir(diretorio):
    return Path(diretorio) if diretorio else RAIZ


def carregar_ontologia(diretorio=None):
    return yaml.safe_load((_dir(diretorio) / "ontology.yaml").read_text(encoding="utf-8"))


def carregar_padrao(tecnica, diretorio=None):
    return yaml.safe_load((_dir(diretorio) / "patterns" / f"{tecnica}.yaml").read_text(encoding="utf-8"))


def carregar_adaptadores(diretorio=None):
    """{fonte: adaptador} lidos de adaptadores/*.yaml."""
    adaptadores = {}
    for caminho in sorted((_dir(diretorio) / "adapters").glob("*.yaml")):
        ad = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
        adaptadores[ad.get("fonte") or caminho.stem] = ad
    return adaptadores


def ancestrais(tipos, nome):
    """O tipo e todos os seus pais, do mais específico ao mais geral."""
    cadeia = []
    while nome:
        if nome in cadeia:
            raise ValueError(f"ciclo na hierarquia de {nome}")
        cadeia.append(nome)
        nome = (tipos.get(nome) or {}).get("pai")
    return cadeia


def mesma_linhagem(tipos, a, b):
    """Verdadeiro se um dos tipos é o outro ou um ancestral do outro."""
    return a in ancestrais(tipos, b) or b in ancestrais(tipos, a)


def compativel(tipos, tipo, permitidos):
    return any(mesma_linhagem(tipos, tipo, p) for p in permitidos)


def lista(valor):
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def lados(salto):
    """(tipo de partida, tipo de chegada) de um salto, conforme o sentido."""
    if salto.get("sentido", "direto") == "inverso":
        return salto.get("para"), salto.get("de")
    return salto.get("de"), salto.get("para")


def validar_ontologia(onto):
    erros = []
    tipos = onto.get("tipos") or {}
    for nome, spec in tipos.items():
        pai = (spec or {}).get("pai")
        if pai and pai not in tipos:
            erros.append(f"tipo {nome}: pai desconhecido {pai}")
    if erros:
        return erros
    for nome in tipos:
        raiz = ancestrais(tipos, nome)[-1]
        definicao = tipos.get(raiz) or {}
        for campo in ("armazenamento", "chave"):
            if campo not in definicao:
                erros.append(f"tipo {nome}: a raiz {raiz} não define {campo}")
        if definicao.get("armazenamento") == "fatos" and "indice" not in definicao:
            erros.append(f"tipo {nome}: a raiz {raiz} é de fatos e não define indice")
    nomes = set()
    for rel in onto.get("relacoes") or []:
        nome = rel.get("nome")
        if nome in nomes:
            erros.append(f"relação duplicada: {nome}")
        nomes.add(nome)
        for lado in ("de", "para"):
            for tipo in rel.get(lado) or []:
                if tipo not in tipos:
                    erros.append(f"relação {nome}: tipo desconhecido {tipo} em {lado}")
            if not rel.get(lado):
                erros.append(f"relação {nome}: {lado} vazio")
    return erros


def validar_padrao(onto, padrao, nome_arquivo):
    erros = []
    tipos = onto["tipos"]
    relacoes = {r["nome"]: r for r in onto["relacoes"]}
    inicio = padrao.get("parte_de")
    if inicio not in tipos:
        return [f"{nome_arquivo}: parte_de desconhecido {inicio}"]
    chegada = {"inicio": inicio}  # id do salto -> tipo em que ele chega

    def conferir_relacao(onde, salto, secao):
        rel = relacoes.get(salto.get("relacao"))
        if rel is None:
            erros.append(f"{onde}: relação desconhecida {salto.get('relacao')}")
            return False
        ok = True
        for lado in ("de", "para"):
            tipo = salto.get(lado)
            if tipo not in tipos:
                erros.append(f"{onde}: tipo desconhecido {tipo}")
                ok = False
            elif not compativel(tipos, tipo, rel[lado]):
                erros.append(
                    f"{onde}: {tipo} não é permitido em '{lado}' de {rel['nome']} "
                    f"(permitidos: {', '.join(rel[lado])})"
                )
                ok = False
        if (secao == "fatos") != (rel.get("armazenamento") == "fatos"):
            erros.append(f"{onde}: {rel['nome']} está na seção errada ({secao})")
            ok = False
        return ok

    for salto in padrao.get("saltos") or []:
        onde = f"{nome_arquivo}: saltos.{salto.get('id')}"
        if not conferir_relacao(onde, salto, "saltos"):
            continue
        if salto.get("sentido", "direto") not in ("direto", "inverso"):
            erros.append(f"{onde}: sentido inválido {salto.get('sentido')}")
            continue
        partida, destino = lados(salto)
        origens = lista(salto.get("a_partir_de"))
        if not origens:
            erros.append(f"{onde}: falta a_partir_de")
        for origem in origens:
            if origem not in chegada:
                erros.append(f"{onde}: a_partir_de aponta para salto inexistente ou posterior: {origem}")
            elif not mesma_linhagem(tipos, partida, chegada[origem]):
                erros.append(
                    f"{onde}: parte de {partida}, mas '{origem}' chega em {chegada[origem]}"
                )
        if salto.get("id") in chegada:
            erros.append(f"{onde}: id repetido")
        chegada[salto.get("id")] = destino

    for fato in padrao.get("fatos") or []:
        onde = f"{nome_arquivo}: fatos.{fato.get('id')}"
        if not conferir_relacao(onde, fato, "fatos"):
            continue
        alvo = fato.get("alvo")
        if alvo not in chegada:
            erros.append(f"{onde}: alvo aponta para salto inexistente: {alvo}")
        elif not mesma_linhagem(tipos, fato["para"], chegada[alvo]):
            erros.append(f"{onde}: busca por {fato['para']}, mas '{alvo}' chega em {chegada[alvo]}")
    return erros


def validar_adaptador(onto, ad, nome_arquivo):
    """Confere tipos, relações, normalizações e nomes locais de um adaptador."""
    erros = []
    tipos = onto["tipos"]
    relacoes = {r["nome"]: r for r in onto["relacoes"]}
    for campo in ("fonte", "indice"):
        if not ad.get(campo):
            erros.append(f"{nome_arquivo}: falta {campo}")
    entidades = ad.get("entidades") or {}
    for local, ent in entidades.items():
        onde = f"{nome_arquivo}: entidades.{local}"
        if not ent.get("campo"):
            erros.append(f"{onde}: falta campo")
        tipo = ent.get("tipo")
        if tipo not in tipos:
            erros.append(f"{onde} (campo {ent.get('campo')}): tipo desconhecido {tipo}")
        elif (tipos[ancestrais(tipos, tipo)[-1]] or {}).get("armazenamento") != "grafo":
            erros.append(f"{onde} (campo {ent.get('campo')}): {tipo} não é entidade do grafo")
        norm = ent.get("normalizacao") or {}
        if norm.get("valor") not in normalizacoes.VALOR:
            erros.append(f"{onde} (campo {ent.get('campo')}): normalização de valor desconhecida {norm.get('valor')}")
        if norm.get("chave") not in normalizacoes.CHAVE:
            erros.append(f"{onde} (campo {ent.get('campo')}): normalização de chave desconhecida {norm.get('chave')}")
    fato = ad.get("fato")
    if fato:
        tipo = fato.get("tipo")
        if tipo not in tipos:
            erros.append(f"{nome_arquivo}: fato.tipo desconhecido {tipo}")
        elif (tipos[ancestrais(tipos, tipo)[-1]] or {}).get("armazenamento") != "fatos":
            erros.append(f"{nome_arquivo}: fato.tipo {tipo} não é um tipo de fato")
        if not fato.get("id"):
            erros.append(f"{nome_arquivo}: falta fato.id")
        for local in lista(fato.get("alvo")):
            if local not in entidades:
                erros.append(f"{nome_arquivo}: fato.alvo cita entidade inexistente {local}")
    ids = set()
    for regra in ad.get("relacoes") or []:
        onde = f"{nome_arquivo}: relacoes.{regra.get('id')}"
        if regra.get("id") in ids:
            erros.append(f"{onde}: id repetido")
        ids.add(regra.get("id"))
        rel = relacoes.get(regra.get("rel"))
        if rel is None:
            erros.append(f"{onde}: relação desconhecida {regra.get('rel')}")
            continue
        if rel.get("armazenamento") == "fatos":
            erros.append(f"{onde}: {rel['nome']} é relação de fatos e não vira aresta")
        for lado in ("de", "para"):
            local = regra.get(lado)
            if local not in entidades:
                erros.append(f"{onde}: {lado} cita entidade inexistente {local}")
                continue
            tipo = entidades[local].get("tipo")
            if tipo in tipos and not compativel(tipos, tipo, rel[lado]):
                erros.append(f"{onde}: {tipo} não é permitido em '{lado}' de {rel['nome']} "
                             f"(permitidos: {', '.join(rel[lado])})")
    return erros


def validar_tudo(diretorio=None):
    raiz = _dir(diretorio)
    onto = carregar_ontologia(raiz)
    erros = validar_ontologia(onto)
    padroes = sorted((raiz / "patterns").glob("*.yaml"))
    adaptadores = sorted((raiz / "adapters").glob("*.yaml"))
    if not erros:
        for caminho in padroes:
            padrao = yaml.safe_load(caminho.read_text(encoding="utf-8"))
            erros += validar_padrao(onto, padrao, caminho.name)
        for caminho in adaptadores:
            ad = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
            erros += validar_adaptador(onto, ad, f"adapters/{caminho.name}")
    return onto, padroes, erros


def main():
    onto, padroes, erros = validar_tudo(sys.argv[1] if len(sys.argv) > 1 else None)
    if erros:
        print("\n".join(erros))
        return 1
    n_ad = len(list((_dir(sys.argv[1] if len(sys.argv) > 1 else None) / "adapters").glob("*.yaml")))
    print(
        f"ok: {len(onto['tipos'])} tipos, {len(onto['relacoes'])} relações, "
        f"{len(padroes)} padrão(ões), {n_ad} adaptador(es)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
