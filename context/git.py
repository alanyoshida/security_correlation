"""Commit automático das decisões, só com os arquivos da decisão.

Usa o executável git, sem biblioteca. O autor é quem decidiu; o committer é a
conta que roda o processo (ou "grafo-de-contexto" quando o git não tem uma).
"""
import os
import re
import subprocess
from pathlib import Path


class ErroDeGit(RuntimeError):
    pass


AUTOR = re.compile(r"^[^<>]+ <[^<>@\s]+@[^<>\s]+>$")


def _git(raiz, *args, env=None):
    r = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise ErroDeGit(f"git {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def raiz_do_repositorio(caminho):
    return Path(_git(caminho, "rev-parse", "--show-toplevel"))


def tem_commits(raiz):
    try:
        _git(raiz, "rev-parse", "--verify", "-q", "HEAD")
        return True
    except ErroDeGit:
        return False


def rastreado(raiz, caminho):
    try:
        _git(raiz, "ls-files", "--error-unmatch", "--", str(caminho))
        return True
    except ErroDeGit:
        return False


def commit(raiz, caminhos, mensagem, autor):
    """Commita só os caminhos dados (criados, alterados ou apagados) e devolve o hash."""
    if not AUTOR.match(autor or ""):
        raise ErroDeGit(f"autor inválido: {autor!r} (use 'Nome <email>')")
    if not tem_commits(raiz):
        raise ErroDeGit("o repositório não tem nenhum commit; faça o commit inicial antes de aprovar")
    relativos = []
    for c in caminhos:
        c = Path(c).resolve().relative_to(Path(raiz).resolve())
        if (Path(raiz) / c).exists() or rastreado(raiz, c):
            relativos.append(str(c))
    env = dict(os.environ)
    try:
        _git(raiz, "config", "user.name")
    except ErroDeGit:
        env.setdefault("GIT_COMMITTER_NAME", "grafo-de-contexto")
        env.setdefault("GIT_COMMITTER_EMAIL", "grafo-de-contexto@localhost")
    _git(raiz, "add", "-A", "--", *relativos)
    _git(raiz, "commit", "--only", "-q", "-m", mensagem, "--author", autor, "--", *relativos, env=env)
    return _git(raiz, "rev-parse", "HEAD")


def desfazer_stage(raiz, caminhos):
    rel = [str(Path(c).resolve().relative_to(Path(raiz).resolve())) for c in caminhos]
    try:
        _git(raiz, "reset", "-q", "--", *rel)
    except ErroDeGit:
        pass
