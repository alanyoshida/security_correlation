#!/usr/bin/env python3
"""Terceiro teste: LinkML com extensão própria (ver PROTOCOLO-EXTENSAO.md).

Grava resultados/extensao.json. Lê arquivos do projeto, sem alterar nenhum.
Uso: .venv/bin/python rodar_extensao.py [X1 X2 X3 X4 X5 X5L3]
"""
import ast
import copy
import difflib
import glob
import importlib.metadata as versoes
import inspect
import json
import random
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

import extensao
import gerar_linkml_ext
import gerar_ontologia
from gerar_linkml import classe_rel
from nomes import AQUI, PROJETO, SEMENTE, tipo_en

sys.path.insert(0, str(PROJETO))
from ontologia import validar  # noqa: E402  (validador do projeto, só leitura)

ESQUEMA = gerar_linkml_ext.SAIDA
ARQUIVOS = AQUI / "ontologia" / "files.linkml.yaml"
BIN = AQUI / ".venv" / "bin"
YAML_DO_PROJETO = PROJETO / "ontologia" / "ontologia.yaml"


def linhas_de_codigo(fonte):
    """Linhas que não são vazias, comentário nem docstring de uma linha."""
    return sum(1 for l in fonte.splitlines() if l.strip() and not l.strip().startswith(("#", '"""')))


def despejar(d):
    return yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=110, default_flow_style=None)


# --- X1: defeitos no arquivo da ontologia -------------------------------------------
def mutantes_x1(onto, base):
    """[(classe, descrição, dicionário YAML, texto LinkML)]. Cada defeito é aplicado nos dois lados."""
    rng = random.Random(SEMENTE)
    tipos, rels = onto["tipos"], onto["relacoes"]
    raizes = [t for t, s in tipos.items() if not s.get("pai")]
    com_pai = [t for t, s in tipos.items() if s.get("pai")]
    de_fatos = [t for t in raizes if tipos[t].get("armazenamento") == "fatos"]
    filhos = {r: [t for t in com_pai if tipos[t]["pai"] == r] for r in raizes}
    lote = []

    def novo(classe, descricao, no_yaml, no_linkml, texto=None):
        y, l = copy.deepcopy(onto), copy.deepcopy(base)
        no_yaml(y)
        no_linkml(l)
        lote.append((classe, descricao, y, texto(l) if texto else despejar(l)))

    def amostra(itens, n=5):
        itens = list(itens)
        return rng.sample(itens, min(n, len(itens)))

    def renomear(d, velha, nova_chave):
        d[nova_chave] = d.pop(velha)

    def c_tipo(l, t):
        return l["classes"][tipo_en(t)]

    def c_rel(l, r):
        return l["classes"][classe_rel(r["nome"])]

    def trocar_origem(l, r):
        uso = c_rel(l, r)["slot_usage"]["subject"]
        (uso if "range" in uso else uso["any_of"][0])["range"] = "Nonexistent"

    for t in amostra(com_pai):
        novo("M01", t, lambda y: y["tipos"][t].update(pai="Inexistente"), lambda l: c_tipo(l, t).update(is_a="Nonexistent"))
    for i in amostra(range(len(rels))):
        r = rels[i]
        novo("M02", r["nome"], lambda y: y["relacoes"][i]["de"].__setitem__(0, "Inexistente"), lambda l: trocar_origem(l, r))
    for t in amostra(raizes):
        novo("M03", t, lambda y: y["tipos"][t].update(armazenamento="grafo2"),
             lambda l: c_tipo(l, t)["annotations"].update(storage="Graph2"))
    transitivas = [i for i, r in enumerate(rels) if r.get("transitiva")]
    locais = [("tipo", t, "armazenamento", "armazenamneto", "storage", "storge") for t in raizes]
    locais += [("tipo", t, "indice", "indce", "index", "indx") for t in de_fatos]
    locais += [("rel", i, "transitiva", "transitva", "transitive", "transitve") for i in transitivas]
    for especie, alvo, pt, pt_errado, en, en_errado in amostra(locais):
        if especie == "tipo":
            novo("M04", f"{alvo}.{pt}", lambda y: renomear(y["tipos"][alvo], pt, pt_errado),
                 lambda l: renomear(c_tipo(l, alvo)["annotations"], en, en_errado))
        else:
            novo("M04", f"{rels[alvo]['nome']}.{pt}", lambda y: renomear(y["relacoes"][alvo], pt, pt_errado),
                 lambda l: renomear(c_rel(l, rels[alvo])["annotations"], en, en_errado))
    for i in amostra(range(len(rels))):
        r = rels[i]

        def duplicado(l):
            bloco = despejar({classe_rel(r["nome"]): c_rel(l, r)})
            bloco = "".join("  " + linha + "\n" for linha in bloco.splitlines())
            return despejar(l).replace("  Container:\n", bloco + "  Container:\n", 1)
        novo("M05", r["nome"], lambda y: y["relacoes"].append(copy.deepcopy(y["relacoes"][i])), lambda l: None, duplicado)
    for t in amostra([r for r in raizes if filhos[r]]):
        filho = filhos[t][0]
        novo("M06", f"{t} <- {filho}", lambda y: y["tipos"][t].update(pai=filho),
             lambda l: c_tipo(l, t).update(is_a=tipo_en(filho)))
    for t in amostra(raizes):
        novo("M07", t, lambda y: y["tipos"][t].pop("armazenamento"), lambda l: c_tipo(l, t)["annotations"].pop("storage"))
    for t in amostra(de_fatos):
        novo("M08", t, lambda y: y["tipos"][t].pop("indice"), lambda l: c_tipo(l, t)["annotations"].pop("index"))
    palavras = [(t, "abstrato", "abstrat", "abstract", "abstrct") for t, s in tipos.items() if s.get("abstrato")]
    palavras += [(t, "pai", "pia", "is_a", "isa") for t in com_pai]
    for t, pt, pt_errado, en, en_errado in amostra(palavras):
        novo("M09", f"{t}.{pt}", lambda y: renomear(y["tipos"][t], pt, pt_errado), lambda l: renomear(c_tipo(l, t), en, en_errado))
    for i in amostra(range(len(rels))):
        r = rels[i]
        novo("M10", r["nome"], lambda y: y["relacoes"][i].update(transitiva="sim"),
             lambda l: c_rel(l, r)["annotations"].update(transitive="sim"))

    sem_descricao = next(t for t, s in tipos.items() if "descricao" not in s)
    novo("C0", "original", lambda y: None, lambda l: None)
    novo("C1", "descrição nova", lambda y: y["tipos"][sem_descricao].update(descricao="Texto novo."),
         lambda l: c_tipo(l, sem_descricao).update(description="Texto novo."))
    novo("C2", "tipo novo válido", lambda y: y["tipos"].update(NovoTipo={"pai": "Recurso"}),
         lambda l: l["classes"].update(NewType={"is_a": "Resource", "title": "NovoTipo"}))
    novo("C3", "relação nova válida", lambda y: y["relacoes"].append({"nome": "NOVA_REL", "de": ["Recurso"], "para": ["BU"]}),
         lambda l: l["classes"].update(NewRel={"is_a": "GraphRelationship", "title": "NOVA_REL", "annotations": {"storage": "Graph"},
                                               "slot_usage": {"subject": {"range": "Resource"}, "object": {"range": "BusinessUnit"}}}))
    return lote


def s0(dicionario):
    try:
        return validar.validar_ontologia(dicionario)
    except Exception as erro:  # o validador atual acusa ciclo com uma exceção
        return [f"exceção {type(erro).__name__}: {erro}"]


class Travou(Exception):
    pass


def _alarme(*_):
    raise Travou()


def s1(caminho):
    """Só ferramentas do LinkML: lint (com metamodelo), carga com resolução de classes, gerador de JSON Schema."""
    from linkml.generators.jsonschemagen import JsonSchemaGenerator
    from linkml.linter.linter import Linter
    from linkml_runtime.utils.schemaview import SchemaView
    signal.signal(signal.SIGALRM, _alarme)
    achados = []
    for nome, passo in (
        ("lint", lambda: [f"{p.level} {p.rule_name}: {p.message}" for p in Linter().lint(str(caminho))]),
        ("carga", lambda: [(sv := SchemaView(str(caminho))) and None, [(sv.class_ancestors(c), sv.class_induced_slots(c))
                                                                          for c in sv.all_classes()]] and []),
        ("gerador", lambda: JsonSchemaGenerator(str(caminho)).serialize() and []),
    ):
        signal.alarm(60)
        try:
            achados += [f"{nome}: {a}"[:200] for a in passo()]
        except Travou:
            achados.append(f"{nome}: TRAVOU (mais de 60 s)")
        except BaseException as erro:
            achados.append(f"{nome}: {type(erro).__name__}: {erro}"[:200])
        finally:
            signal.alarm(0)
    return achados


def x1(onto):
    base = yaml.safe_load(ESQUEMA.read_text(encoding="utf-8"))
    lote, matriz, exemplos = mutantes_x1(onto, base), {}, {}
    with tempfile.TemporaryDirectory() as pasta:
        for n, (classe, descricao, dic, texto) in enumerate(lote):
            caminho = Path(pasta) / f"m{n}.yaml"
            caminho.write_text(texto, encoding="utf-8")
            r1 = s1(caminho)
            try:
                r2 = extensao.conferir_extensao(texto)
            except Exception as erro:
                r2 = [f"{type(erro).__name__}: {erro}"[:200]]
            saidas = {"S0": s0(dic), "S1": r1, "S2": r1 + r2, "S2_so_extensao": r2}
            for sigla, saida in saidas.items():
                cel = matriz.setdefault(classe, {}).setdefault(sigla, {"reprovados": 0, "total": 0})
                cel["total"] += 1
                cel["reprovados"] += bool(saida)
                if saida:
                    exemplos.setdefault(classe, {}).setdefault(sigla, f"{descricao}: {saida[0]}"[:230])
    resumo = {}
    for sigla in ("S0", "S1", "S2"):
        ms = [c for c in matriz if c.startswith("M")]
        resumo[sigla] = {
            "classes_por_completo": sum(matriz[c][sigla]["reprovados"] == matriz[c][sigla]["total"] for c in ms),
            "classes_em_parte": sum(0 < matriz[c][sigla]["reprovados"] < matriz[c][sigla]["total"] for c in ms),
            "mutantes_detectados": sum(matriz[c][sigla]["reprovados"] for c in ms),
            "mutantes": sum(matriz[c][sigla]["total"] for c in ms),
            "alarmes_falsos": sum(matriz[c][sigla]["reprovados"] for c in matriz if c.startswith("C")),
            "controles": sum(matriz[c][sigla]["total"] for c in matriz if c.startswith("C"))}
    travou = sorted({c for c, d in exemplos.items() for v in d.values() if "TRAVOU" in v})
    return {"matriz": matriz, "resumo": resumo, "exemplos": exemplos, "classes_em_que_uma_ferramenta_travou": travou,
            "linhas_de_codigo_nosso": linhas_de_codigo(inspect.getsource(extensao.conferir_extensao)),
            "linhas_do_esquema_da_extensao": linhas_de_codigo(extensao.EXTENSAO.read_text(encoding="utf-8")),
            "linhas_do_validador_atual": linhas_de_codigo(inspect.getsource(validar.validar_ontologia))
            + linhas_de_codigo(inspect.getsource(validar.ancestrais))}


def s1_sensibilidade(caminho):
    """Análise posterior ao resultado: lint com a configuração "recommended" (só erros) e gen-owl."""
    from linkml.generators.owlgen import OwlSchemaGenerator
    from linkml.linter.linter import Linter
    signal.signal(signal.SIGALRM, _alarme)
    saida = {}
    for nome, passo in (
        ("lint_recomendado", lambda: [f"{p.rule_name}: {p.message}" for p in Linter({"extends": "recommended"}).lint(str(caminho))
                                      if str(p.level) == "error"]),
        ("gen_owl", lambda: OwlSchemaGenerator(str(caminho)).serialize() and []),
    ):
        signal.alarm(60)
        try:
            saida[nome] = [str(a)[:200] for a in passo()]
        except Travou:
            saida[nome] = ["TRAVOU (mais de 60 s)"]
        except BaseException as erro:
            saida[nome] = [f"{type(erro).__name__}: {erro}"[:200]]
        finally:
            signal.alarm(0)
    return saida


def x1s(onto):
    base = yaml.safe_load(ESQUEMA.read_text(encoding="utf-8"))
    matriz, exemplos = {}, {}
    with tempfile.TemporaryDirectory() as pasta:
        for n, (classe, descricao, _, texto) in enumerate(mutantes_x1(onto, base)):
            caminho = Path(pasta) / f"m{n}.yaml"
            caminho.write_text(texto, encoding="utf-8")
            s = s1_sensibilidade(caminho)
            s["lint_recomendado_mais_extensao"] = s["lint_recomendado"] + extensao.conferir_extensao(texto)
            for sigla, achados in s.items():
                cel = matriz.setdefault(classe, {}).setdefault(sigla, {"reprovados": 0, "total": 0})
                cel["total"] += 1
                cel["reprovados"] += bool(achados)
                if achados:
                    exemplos.setdefault(classe, {}).setdefault(sigla, f"{descricao}: {achados[0]}"[:230])
    ms = [c for c in matriz if c.startswith("M")]
    resumo = {sigla: {"classes_por_completo": sum(matriz[c][sigla]["reprovados"] == matriz[c][sigla]["total"] for c in ms),
                      "mutantes_detectados": sum(matriz[c][sigla]["reprovados"] for c in ms),
                      "alarmes_falsos": sum(matriz[c][sigla]["reprovados"] for c in matriz if c.startswith("C"))}
              for sigla in ("lint_recomendado", "gen_owl", "lint_recomendado_mais_extensao")}
    return {"matriz": matriz, "resumo": resumo, "exemplos": exemplos}


# --- X2: edição automática ------------------------------------------------------------
def funcoes_do_projeto():
    """editar_ontologia e o que ela usa, tirados do arquivo do projeto sem importar o módulo."""
    fonte = (PROJETO / "descoberta" / "decisao.py").read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    quero = {"MARCADOR", "Recusa", "subir_versao", "editar_ontologia"}
    nos = [n for n in arvore.body if getattr(n, "name", None) in quero
           or (isinstance(n, ast.Assign) and n.targets[0].id in quero)]
    ambiente = {"yaml": yaml, "re": re}
    exec(compile(ast.Module(nos, []), "decisao.py", "exec"), ambiente)
    linhas = sum(linhas_de_codigo(ast.get_source_segment(fonte, n)) for n in nos
                 if getattr(n, "name", None) in ("subir_versao", "editar_ontologia"))
    return ambiente["editar_ontologia"], linhas


def so_insercao(antes, depois, linha_da_versao):
    """Verdadeiro se nada do texto anterior foi alterado ou removido, salvo a linha da versão."""
    a, d = antes.split("\n"), depois.split("\n")
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, d, autojunk=False).get_opcodes():
        if op in ("equal", "insert"):
            continue
        if op == "replace" and i2 - i1 == 1 and j2 - j1 == 1 and a[i1].startswith(linha_da_versao):
            continue
        return False
    return True


def sem_relacao_no_yaml(texto, nome):
    linhas, saida, pulando = texto.split("\n"), [], False
    for linha in linhas:
        if linha == f"  - nome: {nome}":
            pulando = True
            continue
        if pulando and (linha.startswith("  - nome:") or not linha.strip() or linha.startswith("  #")):
            pulando = False
        if not pulando:
            saida.append(linha)
    return "\n".join(saida)


def x2(onto):
    editar_yaml, linhas_atual = funcoes_do_projeto()
    original = YAML_DO_PROJETO.read_text(encoding="utf-8")
    proposta = yaml.safe_load((PROJETO / "propostas/pendentes/rel-331ea75f07.yaml").read_text(encoding="utf-8"))
    casos = []
    for r in onto["relacoes"]:
        sem = {**onto, "relacoes": [x for x in onto["relacoes"] if x["nome"] != r["nome"]]}
        relacao = {"nome": r["nome"], "de": r["de"], "para": r["para"],
                   "descricao": " ".join(r.get("descricao", "Reposta no teste.").split())}
        casos.append((r["nome"], relacao, "prop-teste", sem_relacao_no_yaml(original, r["nome"]),
                      gerar_linkml_ext.texto(sem), sem["relacoes"]))
    casos.append((proposta["relacao"], proposta["diff"]["ontologia"]["relacao"], proposta["id"], original,
                  ESQUEMA.read_text(encoding="utf-8"), onto["relacoes"]))
    linhas, acrescidas = [], {"yaml": [], "linkml": []}
    for nome, relacao, pid, texto_yaml, texto_linkml, outras in casos:
        esperado = {**relacao, "proposta": pid}
        resultado = {"caso": nome}
        for lado, editar, texto, ler, versao in (("yaml", editar_yaml, texto_yaml, yaml.safe_load, "versao:"),
                                                 ("linkml", extensao.editar_linkml, texto_linkml, extensao.ler, "version:")):
            try:
                novo, nova_versao = editar(texto, relacao, pid)
                lido = ler(novo)
                rels = {x["nome"]: x for x in lido["relacoes"]}
                resultado[lado] = {
                    "relacao_certa": rels.get(nome) == esperado,
                    "demais_iguais": [x for x in lido["relacoes"] if x["nome"] != nome] == outras,
                    "versao_subiu": lido["versao"] == nova_versao == "0.2.0",
                    "so_insercao": so_insercao(texto, novo, versao),
                    "comentarios_preservados": sum(l.lstrip().startswith("#") for l in novo.split("\n"))
                    == sum(l.lstrip().startswith("#") for l in texto.split("\n"))}
                acrescidas[lado].append(novo.count("\n") - texto.count("\n"))
            except Exception as erro:
                resultado[lado] = {"erro": f"{type(erro).__name__}: {erro}"[:200]}
            resultado[lado]["ok"] = all(v is True for v in resultado[lado].values())
        linhas.append(resultado)
    # o arquivo editado no caso real também tem de passar pelas ferramentas do LinkML e pela extensão
    novo, _ = extensao.editar_linkml(ESQUEMA.read_text(encoding="utf-8"), proposta["diff"]["ontologia"]["relacao"], proposta["id"])
    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "editado.yaml"
        caminho.write_text(novo, encoding="utf-8")
        aceite = {"S1": s1(caminho), "extensao": extensao.conferir_extensao(novo)}
    return {"casos": linhas, "ok_yaml": sum(l["yaml"]["ok"] for l in linhas), "ok_linkml": sum(l["linkml"]["ok"] for l in linhas),
            "total": len(linhas), "linhas_da_funcao_atual": linhas_atual,
            "linhas_da_funcao_linkml": linhas_de_codigo(inspect.getsource(extensao.editar_linkml)),
            "linhas_acrescidas_por_relacao": {k: statistics.median(v) for k, v in acrescidas.items() if v},
            "caso_real_conferido_pelas_ferramentas": aceite}


# --- X3: leitura ----------------------------------------------------------------------
def x3(onto):
    texto = ESQUEMA.read_text(encoding="utf-8")
    lido = extensao.ler(texto)
    diferencas = [k for k in set(onto) | set(lido) if onto.get(k) != lido.get(k)]

    def erros_com(o):
        saida = {"ontologia": validar.validar_ontologia(o)}
        for caminho in sorted((PROJETO / "ontologia/padroes").glob("*.yaml")):
            saida[caminho.name] = validar.validar_padrao(o, yaml.safe_load(caminho.read_text(encoding="utf-8")), caminho.name)
        for caminho in sorted((PROJETO / "ontologia/adaptadores").glob("*.yaml")):
            saida[caminho.name] = validar.validar_adaptador(o, yaml.safe_load(caminho.read_text(encoding="utf-8")), caminho.name)
        return saida
    com_original, com_lido = erros_com(onto), erros_com(lido)
    locais = subprocess.run(["grep", "-rlE", r"carregar_ontologia|onto\[", "--include=*.py", "--exclude-dir=.venv",
                             "--exclude-dir=experimentos", "--exclude-dir=tests", str(PROJETO)], capture_output=True, text=True).stdout.split()
    usos = subprocess.run(["grep", "-rcE", r"onto\[|onto\.get\(", "--include=*.py", "--exclude-dir=.venv",
                           "--exclude-dir=experimentos", "--exclude-dir=tests", str(PROJETO)], capture_output=True, text=True).stdout
    return {"dicionario_igual": lido == onto, "chaves_diferentes": sorted(diferencas),
            "linhas_da_funcao": linhas_de_codigo(inspect.getsource(extensao.ler)),
            "arquivos_validados": len(com_lido), "erros_com_o_original": sum(map(len, com_original.values())),
            "erros_com_o_lido": sum(map(len, com_lido.values())), "validadores_dao_o_mesmo": com_original == com_lido,
            "arquivos_do_projeto_que_leem_a_ontologia": len(locais),
            "usos_do_dicionario_no_projeto": sum(int(l.rsplit(":", 1)[1]) for l in usos.split() if ":" in l),
            "usa_biblioteca_do_linkml": False}


# --- X4: gramática dos outros arquivos ----------------------------------------------------
def x4():
    from linkml.linter.linter import Linter
    from linkml.validator import Validator
    from linkml.validator.plugins import JsonschemaValidationPlugin
    v = Validator(str(ARQUIVOS), validation_plugins=[JsonschemaValidationPlugin(closed=True)])
    grupos = (("adaptador", "ontologia/adaptadores/*.yaml", "Adapter", {"entidades"}),
              ("padrao", "ontologia/padroes/*.yaml", "Pattern", set()),
              ("proposta", "propostas/*/*.yaml", "Proposal", set()))
    saida = {"lint": [f"{p.level}: {p.message}"[:160] for p in Linter().lint(str(ARQUIVOS))],
             "linhas_do_esquema": linhas_de_codigo(ARQUIVOS.read_text(encoding="utf-8"))}
    for nome, padrao, classe, mapas_por_nome in grupos:
        arquivos = [f for f in sorted(glob.glob(str(PROJETO / padrao))) if Path(f).name != "relatorio.yaml"]
        aceitos, mutantes, rejeitados, escaparam = 0, 0, 0, []
        for f in arquivos:
            d = yaml.safe_load(Path(f).read_text(encoding="utf-8"))
            aceitos += not list(v.iter_results(d, classe))
            caminhos = [(k,) for k in d]
            for k, valor in d.items():
                if k in mapas_por_nome and isinstance(valor, dict) and valor:
                    primeiro = next(iter(valor))
                    caminhos += [(k, primeiro, kk) for kk in valor[primeiro]]
                elif isinstance(valor, dict):
                    caminhos += [(k, kk) for kk in valor]
                elif isinstance(valor, list) and valor and isinstance(valor[0], dict):
                    caminhos += [(k, 0, kk) for kk in valor[0]]
            for caminho in caminhos:
                m = copy.deepcopy(d)
                alvo = m
                for passo in caminho[:-1]:
                    alvo = alvo[passo]
                alvo[caminho[-1] + "x"] = alvo.pop(caminho[-1])
                mutantes += 1
                if list(v.iter_results(m, classe)):
                    rejeitados += 1
                else:
                    escaparam.append(f"{Path(f).name}: {'.'.join(map(str, caminho))}")
        saida[nome] = {"arquivos": len(arquivos), "aceitos": aceitos, "mutantes_de_digitacao": mutantes,
                       "rejeitados": rejeitados, "escaparam": escaparam[:10]}
    total = sum(saida[g[0]]["mutantes_de_digitacao"] for g in grupos)
    saida["parcela_rejeitada"] = round(sum(saida[g[0]]["rejeitados"] for g in grupos) / total, 4)
    saida["todos_os_reais_aceitos"] = all(saida[g[0]]["aceitos"] == saida[g[0]]["arquivos"] for g in grupos)
    return saida


# --- X5: medidas descritivas -------------------------------------------------------------
def blocos(texto, secao, inicio):
    """Tamanho, em linhas úteis, de cada declaração dentro de uma seção de nível superior."""
    tamanhos, dentro, atual = {}, False, None
    for linha in texto.split("\n"):
        if re.match(r"^\S", linha):
            dentro = linha.startswith(secao + ":")
            atual = None
            continue
        if not dentro or not linha.strip() or linha.strip().startswith("#"):
            continue
        m = re.match(inicio, linha)
        if m:
            atual = m.group(1)
            tamanhos[atual] = 0
        if atual:
            tamanhos[atual] += 1
    return tamanhos


def fecho(pacote):
    """Pacotes instalados junto com `pacote` (dependências obrigatórias, transitivas)."""
    vistos, fila = set(), [pacote]
    while fila:
        nome = re.sub(r"[-_.]+", "-", fila.pop()).lower()
        if nome in vistos:
            continue
        try:
            requisitos = versoes.requires(nome) or []
        except versoes.PackageNotFoundError:
            continue
        vistos.add(nome)
        for r in requisitos:
            if "extra ==" in r:
                continue
            fila.append(re.split(r"[\s;<>=!~\[(]", r, maxsplit=1)[0])
    return len(vistos)


def mediana_ms(funcao, vezes=20):
    amostras = []
    for _ in range(vezes):
        t = time.perf_counter()
        funcao()
        amostras.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(amostras), 2)


def x5(onto):
    from linkml.linter.linter import Linter
    from linkml_runtime.utils.schemaview import SchemaView
    yml, lk = YAML_DO_PROJETO.read_text(encoding="utf-8"), ESQUEMA.read_text(encoding="utf-8")
    en_tipos = {tipo_en(t) for t in onto["tipos"]}
    en_rels = {classe_rel(r["nome"]) for r in onto["relacoes"]}
    cls = blocos(lk, "classes", r"^  (\w+):")
    tam = {"tipo": {"yaml": list(blocos(yml, "tipos", r"^  (\w+):").values()), "linkml": [v for k, v in cls.items() if k in en_tipos]},
           "relacao": {"yaml": list(blocos(yml, "relacoes", r"^  - nome: (\w+)").values()),
                       "linkml": [v for k, v in cls.items() if k in en_rels]}}
    gerados = AQUI / "resultados" / "linkml-ext"
    gerados.mkdir(parents=True, exist_ok=True)
    geradores = {}
    for g in ("owl", "shacl", "json-schema"):
        p = subprocess.run([str(BIN / f"gen-{g}"), str(ESQUEMA)], capture_output=True, text=True)
        (gerados / f"saida.{g}").write_text(p.stdout, encoding="utf-8")
        geradores[g] = {"codigo_de_saida": p.returncode, "linhas": p.stdout.count("\n")}
    p = subprocess.run([str(BIN / "gen-doc"), "-d", str(gerados / "doc"), str(ESQUEMA)], capture_output=True, text=True)
    geradores["doc"] = {"codigo_de_saida": p.returncode, "paginas": len(list((gerados / "doc").glob("*.md")))}
    medida = lambda t: {"linhas": t.count("\n"), "caracteres": len(t)}
    return {
        "linhas_por_declaracao": {k: {lado: {"mediana": statistics.median(v), "min": min(v), "max": max(v), "n": len(v)}
                                      for lado, v in d.items()} for k, d in tam.items()},
        "tamanho": {"yaml": medida(yml), "linkml_com_extensao": medida(lk),
                    "razao_linhas": round(lk.count("\n") / yml.count("\n"), 2), "razao_caracteres": round(len(lk) / len(yml), 2)},
        "leitura_ms": {"yaml_hoje": mediana_ms(lambda: yaml.safe_load(yml)), "linkml_so_pyyaml": mediana_ms(lambda: extensao.ler(lk)),
                       "linkml_pela_biblioteca": mediana_ms(lambda: SchemaView(str(ESQUEMA)).all_classes(), 5)},
        "pacotes_instalados": {"pyyaml": fecho("pyyaml"), "linkml-runtime": fecho("linkml-runtime"), "linkml": fecho("linkml")},
        "avisos_do_lint": len(list(Linter().lint(str(ESQUEMA)))),
        "geradores": geradores,
        "comentarios_no_yaml_do_projeto": sum(l.strip().startswith("#") or "   # " in l for l in yml.split("\n")),
    }


def x5l3(onto):
    """Repete L3 e L5 do segundo teste com o arquivo que tem a extensão."""
    import mutantes
    import rodar_linkml
    rodar_linkml.ESQUEMA = ESQUEMA
    rodar_linkml.GERADOS = AQUI / "resultados" / "linkml-ext"
    grafo = json.loads((AQUI / "dados/grafo_completo.json").read_text(encoding="utf-8"))
    l5 = rodar_linkml.l5(onto)
    l3 = rodar_linkml.l3(mutantes.gerar(grafo, onto))
    anterior = json.loads((AQUI / "resultados/linkml.json").read_text(encoding="utf-8"))["L3"]
    return {"L5": l5, "resumo": l3["resumo"], "classes_detectadas_por_V6_ou_V7": l3["classes_detectadas_por_V6_ou_V7"],
            "matriz_igual_a_do_segundo_teste": l3["matriz"] == anterior["matriz"]}


def main():
    gerar_linkml_ext.main()
    onto = gerar_ontologia.carregar()
    caminho = AQUI / "resultados/extensao.json"
    pedidas = set(sys.argv[1:])
    r = json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}
    r["ambiente"] = {"bibliotecas": {p: versoes.version(p) for p in ("linkml", "linkml-runtime", "PyYAML", "jsonschema")},
                     "python": sys.version.split()[0], "semente": SEMENTE}
    for nome, fn in (("X3", lambda: x3(onto)), ("X2", lambda: x2(onto)), ("X1", lambda: x1(onto)), ("X1S", lambda: x1s(onto)), ("X4", x4),
                     ("X5", lambda: x5(onto)), ("X5L3", lambda: x5l3(onto))):
        if (pedidas and nome not in pedidas) or (not pedidas and nome in ("X5L3", "X1S")):
            continue
        t = time.perf_counter()
        r[nome] = fn()
        print(f"{nome} pronto em {time.perf_counter() - t:.1f}s", flush=True)
        caminho.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("gravado em", caminho)


if __name__ == "__main__":
    main()
