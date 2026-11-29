"""Aprovação e rejeição de propostas por uma pessoa. Usado pelo comando e pelo portal.

A aprovação vale na hora: grava o adaptador (e a ontologia, se houver relação nova),
faz um commit só com esses arquivos, tendo quem aprovou como autor, e reprocessa a
fonte afetada. Uma trava serializa as decisões.
"""
import fcntl
import re
from contextlib import contextmanager
from datetime import datetime, timezone

import yaml

from context import git
from context.load import recarregar_fonte
from discovery import proposals as propostas, trial as teste
from discovery.workspace import Espaco, gravar_yaml
from ontology import validate as validar

MARCADOR = "  # --- Aprovadas por proposta ---"
NOME_DE_RELACAO = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


class Recusa(ValueError):
    """A decisão não foi aplicada; nada mudou."""


@contextmanager
def trava(espaco):
    espaco.propostas.mkdir(parents=True, exist_ok=True)
    with open(espaco.propostas / ".trava", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def agora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def subir_versao(versao):
    maior, menor, _ = (int(x) for x in versao.split("."))
    return f"{maior}.{menor + 1}.0"


def editar_ontologia(texto, relacao, proposta_id):
    """Acrescenta a relação logo abaixo do marcador e sobe a versão menor, sem tocar nos comentários."""
    if MARCADOR not in texto:
        raise Recusa("ontology.yaml não tem o marcador '# --- Aprovadas por proposta ---'")
    bloco = (f"  - nome: {relacao['nome']}\n"
             f"    de: [{', '.join(relacao['de'])}]\n"
             f"    para: [{', '.join(relacao['para'])}]\n"
             f"    descricao: {yaml.safe_dump(relacao['descricao'], allow_unicode=True, width=1000).strip().removesuffix('...').strip()}\n"
             f"    proposta: {proposta_id}\n")
    linhas = texto.split("\n")
    i = next(n for n, l in enumerate(linhas) if l == MARCADOR)
    while i + 1 < len(linhas) and linhas[i + 1].startswith("  #"):
        i += 1
    texto = "\n".join(linhas[: i + 1]) + "\n" + bloco + "\n".join(linhas[i + 1:])
    m = re.search(r"^versao: (\S+)$", texto, re.M)
    nova = subir_versao(m.group(1))
    return texto[: m.start(1)] + nova + texto[m.end(1):], nova


def _ler_historico(espaco):
    if espaco.historico.exists():
        return yaml.safe_load(espaco.historico.read_text(encoding="utf-8")) or []
    return []


def _backup(caminhos):
    return {c: (c.read_bytes() if c.exists() else None) for c in caminhos}


def _restaurar(backup):
    for c, conteudo in backup.items():
        if conteudo is None:
            if c.exists():
                c.unlink()
        else:
            c.write_bytes(conteudo)


def _commitar(espaco, backup, mensagem, revisor):
    caminhos = list(backup)
    try:
        raiz = git.raiz_do_repositorio(espaco.raiz)
        return git.commit(raiz, caminhos, mensagem, revisor)
    except git.ErroDeGit as erro:
        _restaurar(backup)
        try:
            git.desfazer_stage(git.raiz_do_repositorio(espaco.raiz), caminhos)
        except git.ErroDeGit:
            pass
        raise Recusa(f"commit falhou, nada foi alterado: {erro}") from erro


def aprovar(id_, revisor, espaco=None, grafo=None, fatos=None, nome_relacao=None, justificativa=None,
            reprocessar=True):
    """Aprova uma proposta pendente. Devolve o commit, a versão da ontologia e o reprocessamento."""
    espaco = espaco or Espaco()
    if not git.AUTOR.match(revisor or ""):
        raise Recusa("informe o revisor como 'Nome <email>'")
    with trava(espaco):
        estado, caminho = espaco.onde_esta(id_)
        if estado != "pendentes":
            raise Recusa(f"a proposta {id_} não está pendente (está em {estado})")
        p = espaco.ler(id_)
        for dep in p.get("depende_de") or []:
            if espaco.onde_esta(dep)[0] != "aprovadas":
                raise Recusa(f"aprove antes a proposta de que esta depende: {dep}")
        onto = validar.carregar_ontologia(espaco.ontologia)
        if p["especie"] == "relacao_nova":
            if not nome_relacao:
                raise Recusa("relação nova precisa do nome final")
            if not NOME_DE_RELACAO.match(nome_relacao):
                raise Recusa("o nome da relação deve ser em maiúsculas, com letras, números e _")
            if any(r["nome"] == nome_relacao for r in onto["relacoes"]):
                raise Recusa(f"já existe uma relação {nome_relacao}")
            p = propostas.renomear_relacao(p, nome_relacao)
        adaptadores = validar.carregar_adaptadores(espaco.ontologia)
        erros = propostas.validar_diff(onto, adaptadores, p)
        if erros:
            raise Recusa(f"a proposta não passa no validador: {erros}")
        _, novos = propostas.aplicar_diff(onto, adaptadores, p)

        arq_adaptador = espaco.adaptadores / f"{p['fonte']}.yaml"
        arq_ontologia = espaco.ontologia / "ontology.yaml"
        destino = espaco.pasta("aprovadas") / f"{id_}.yaml"
        backup = _backup([arq_adaptador, arq_ontologia, espaco.historico, caminho, destino])

        versao = onto["versao"]
        try:
            if p["especie"] == "relacao_nova":
                texto, versao = editar_ontologia(arq_ontologia.read_text(encoding="utf-8"),
                                                 p["diff"]["ontologia"]["relacao"], id_)
                arq_ontologia.write_text(texto, encoding="utf-8")
                if validar.validar_ontologia(validar.carregar_ontologia(espaco.ontologia)):
                    raise Recusa("a ontologia editada não passa no validador")
            gravar_yaml(arq_adaptador, novos[p["fonte"]])
            if validar.validar_adaptador(validar.carregar_ontologia(espaco.ontologia), novos[p["fonte"]], arq_adaptador.name):
                raise Recusa("o adaptador editado não passa no validador")
            quando = agora()
            historico = _ler_historico(espaco) + [{
                "versao": versao, "proposta": id_, "especie": p["especie"], "fonte": p["fonte"],
                "resumo": p["resumo"], "aprovado_por": revisor, "quando": quando,
                **({"relacao": p["relacao"]} if p["especie"] != "mapeamento" else {}),
                **({"justificativa": justificativa} if justificativa else {})}]
            gravar_yaml(espaco.historico, historico)
            p.update({"estado": "aprovada", "decisao": {
                "acao": "aprovada", "por": revisor, "quando": quando, "ontologia_versao": versao,
                **({"justificativa": justificativa} if justificativa else {})}})
            if p.get("teste"):
                p["teste"]["ativo"] = False
            gravar_yaml(destino, p)
            caminho.unlink()
        except Exception:
            _restaurar(backup)
            raise
        mensagem = f"ontologia: aprova {id_} ({p['especie']})\n\n{p['resumo']}"
        if justificativa:
            mensagem += f"\n\nJustificativa: {justificativa}"
        commit = _commitar(espaco, backup, mensagem, revisor)

    resultado = {"proposta": id_, "commit": commit, "ontologia_versao": versao}
    if reprocessar:
        try:
            resultado["reprocessamento"] = recarregar_fonte(p["fonte"], grafo, fatos, espaco.ontologia, proposta=id_)
        except Exception as erro:  # a aprovação já vale; o reprocessamento pode ser repetido
            resultado["reprocessamento"] = {"erro": str(erro),
                                            "repetir": f"python3 -m context.load --fonte {p['fonte']}"}
    return resultado


def rejeitar(id_, revisor, motivo, espaco=None, grafo=None, fatos=None):
    espaco = espaco or Espaco()
    if not git.AUTOR.match(revisor or ""):
        raise Recusa("informe o revisor como 'Nome <email>'")
    if not (motivo or "").strip():
        raise Recusa("a rejeição precisa de um motivo")
    with trava(espaco):
        estado, caminho = espaco.onde_esta(id_)
        if estado not in ("pendentes", "invalidas"):
            raise Recusa(f"a proposta {id_} não está pendente (está em {estado})")
        p = espaco.ler(id_)
        if (p.get("teste") or {}).get("ativo"):
            teste.descartar(id_, espaco, grafo, fatos, atualizar_arquivo=False)
        destino = espaco.pasta("rejeitadas") / f"{id_}.yaml"
        backup = _backup([caminho, destino])
        p.update({"estado": "rejeitada", "teste": None,
                  "decisao": {"acao": "rejeitada", "por": revisor, "quando": agora(), "motivo": motivo}})
        gravar_yaml(destino, p)
        caminho.unlink()
        commit = _commitar(espaco, backup, f"ontologia: rejeita {id_} ({p['especie']})\n\n{p['resumo']}\n\nMotivo: {motivo}", revisor)
    return {"proposta": id_, "commit": commit}
