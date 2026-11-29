"""Avaliação contra o gabarito dos dados sintéticos: tirar e redescobrir.

Numa cópia da ontologia, remove uma relação, a regra que a usa e um mapeamento
conhecido; recarrega os armazenamentos com essa cópia; roda a descoberta; compara
com o gabarito; e recarrega o estado normal no fim, mesmo em caso de erro.

ATENÇÃO: recarrega os bancos locais por inteiro (duas vezes).
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from contexto.carga import carregar
from descoberta.descobrir import descobrir
from descoberta.espaco import Espaco
from ontologia import validar


def remover_relacao(texto, nome):
    """Retira o bloco "- nome: X" da lista de relações, sem mexer no resto do arquivo."""
    padrao = re.compile(rf"^  - nome: {re.escape(nome)}\n(?:    .*\n)*", re.M)
    novo, n = padrao.subn("", texto)
    if n != 1:
        raise ValueError(f"relação {nome} não encontrada")
    return novo


def preparar_copia(destino, gabarito, ontologia_origem=None):
    """Cria em destino um espaço com a ontologia copiada, as remoções do gabarito e um repositório git."""
    origem = Path(ontologia_origem) if ontologia_origem else Espaco().ontologia
    destino = Path(destino)
    shutil.copytree(origem, destino / "ontologia")
    remover = gabarito["redescoberta"]["remover"]
    arq = destino / "ontologia" / "ontologia.yaml"
    arq.write_text(remover_relacao(arq.read_text(encoding="utf-8"), remover["relacao"]), encoding="utf-8")
    fonte, regra = remover["regra"]
    arq = destino / "ontologia" / "adaptadores" / f"{fonte}.yaml"
    ad = yaml.safe_load(arq.read_text(encoding="utf-8"))
    ad["relacoes"] = [r for r in ad["relacoes"] if r["id"] != regra]
    arq.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    fonte, entidade = remover["entidade"]
    arq = destino / "ontologia" / "adaptadores" / f"{fonte}.yaml"
    ad = yaml.safe_load(arq.read_text(encoding="utf-8"))
    del ad["entidades"][entidade]
    ad["fato"]["alvo"] = [a for a in validar.lista(ad["fato"].get("alvo")) if a != entidade]
    arq.write_text(yaml.safe_dump(ad, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "cópia para avaliação"]):
        subprocess.run(["git", "-C", str(destino), *args], check=True, capture_output=True,
                       env={"GIT_AUTHOR_NAME": "avaliacao", "GIT_AUTHOR_EMAIL": "avaliacao@localhost",
                            "GIT_COMMITTER_NAME": "avaliacao", "GIT_COMMITTER_EMAIL": "avaliacao@localhost",
                            "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(destino)})
    return Espaco(destino)


def comparar(relatorio, geradas, gabarito, tipos):
    """Acertos, propostas que faltaram, falsas e o resultado de cada armadilha."""
    esperados_map = gabarito["mapeamentos"] + gabarito["redescoberta"]["mapeamentos"]
    esperados_rel = gabarito["relacoes"] + gabarito["redescoberta"]["relacoes"]
    aceitaveis = gabarito["aceitaveis"]
    acertos, falsas, aceitas = [], [], []
    encontrados = set()
    for p in geradas:
        if p["especie"] == "mapeamento":
            alvo = next((i for i, e in enumerate(esperados_map) if (e["fonte"], e["campo"], e["tipo"])
                         == (p["fonte"], p["campo"], p["tipo"])), None)
            if alvo is not None:
                encontrados.add(("map", alvo))
                acertos.append(p["resumo"])
            elif any((a["campo"], a["tipo"]) == (p["campo"], p["tipo"]) for a in aceitaveis["mapeamentos"]):
                aceitas.append(p["resumo"])
            else:
                falsas.append(p["resumo"])
            continue
        alvo = next((i for i, e in enumerate(esperados_rel) if e["fonte"] == p["fonte"] and e["especie"] == p["especie"]
                     and validar.mesma_linhagem(tipos, e["de"], p["de"]["tipo"])
                     and validar.mesma_linhagem(tipos, e["para"], p["para"]["tipo"])), None)
        if alvo is not None:
            encontrados.add(("rel", alvo))
            acertos.append(p["resumo"])
        elif any(a["especie"] == p["especie"] and a["rel"] == p["relacao"] for a in aceitaveis["relacoes"]):
            aceitas.append(p["resumo"])
        else:
            falsas.append(p["resumo"])
    faltaram = [f"{e['fonte']}.{e['campo']} -> {e['tipo']}" for i, e in enumerate(esperados_map) if ("map", i) not in encontrados]
    faltaram += [f"{e['fonte']}: {e['de']} -> {e['para']}" for i, e in enumerate(esperados_rel) if ("rel", i) not in encontrados]
    armadilhas = []
    for a in gabarito["armadilhas"]:
        campo = next((c for c in relatorio["fontes"].get(a["fonte"], {}).get("campos", []) if c["campo"] == a["campo"]), None)
        obtido = campo["classe"] if campo else "ausente"
        armadilhas.append({**a, "obtido": obtido, "ok": obtido == a["motivo"]})
    return {"acertos": acertos, "faltaram": faltaram, "aceitaveis": aceitas, "falsas": falsas,
            "armadilhas": armadilhas}


def avaliar(origem="dados/sintetico", grafo=None, fatos=None, manter_copia=None):
    from contexto.armazenamentos import Fatos, Grafo
    grafo, fatos = grafo or Grafo(), fatos or Fatos()
    gabarito = json.loads(Path(origem, "descoberta_gabarito.json").read_text(encoding="utf-8"))
    tmp = tempfile.TemporaryDirectory()
    try:
        espaco = preparar_copia(Path(tmp.name) / "espaco", gabarito)
        carga = carregar(origem, grafo, fatos, espaco.ontologia)
        relatorio, geradas = descobrir(espaco, grafo, fatos)
        onto = validar.carregar_ontologia(espaco.ontologia)
        resultado = comparar(relatorio, geradas, gabarito, onto["tipos"])
        resultado["medidas"] = relatorio["medidas"]
        resultado["carga_da_copia_confere"] = carga["confere"]
        resultado["removido"] = gabarito["redescoberta"]["remover"]
        if manter_copia:
            shutil.copytree(espaco.raiz, manter_copia, dirs_exist_ok=True)
        return resultado
    finally:
        try:
            restaurado = carregar(origem, grafo, fatos)
            if not restaurado["confere"]:
                raise RuntimeError("a carga de restauração não conferiu; rode python3 -m contexto.carga")
        finally:
            tmp.cleanup()
