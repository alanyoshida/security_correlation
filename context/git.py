"""Automatic commit of the decisions, with only the files of the decision.

Uses the git executable, without a library. The author is whoever decided; the
committer is the account running the process (or "grafo-de-contexto" when git
has none).
"""
import os
import re
import subprocess
from pathlib import Path


class GitError(RuntimeError):
    pass


AUTHOR = re.compile(r"^[^<>]+ <[^<>@\s]+@[^<>\s]+>$")


def _git(root, *args, env=None):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise GitError(f"git {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def repository_root(path):
    return Path(_git(path, "rev-parse", "--show-toplevel"))


def has_commits(root):
    try:
        _git(root, "rev-parse", "--verify", "-q", "HEAD")
        return True
    except GitError:
        return False


def is_tracked(root, path):
    try:
        _git(root, "ls-files", "--error-unmatch", "--", str(path))
        return True
    except GitError:
        return False


def commit(root, paths, message, author):
    """Commits only the given paths (created, changed or deleted) and returns the hash."""
    if not AUTHOR.match(author or ""):
        raise GitError(f"invalid author: {author!r} (use 'Name <email>')")
    if not has_commits(root):
        raise GitError("the repository has no commits; make the initial commit before approving")
    relative = []
    for c in paths:
        c = Path(c).resolve().relative_to(Path(root).resolve())
        if (Path(root) / c).exists() or is_tracked(root, c):
            relative.append(str(c))
    env = dict(os.environ)
    try:
        _git(root, "config", "user.name")
    except GitError:
        env.setdefault("GIT_COMMITTER_NAME", "grafo-de-contexto")
        env.setdefault("GIT_COMMITTER_EMAIL", "grafo-de-contexto@localhost")
    _git(root, "add", "-A", "--", *relative)
    _git(root, "commit", "--only", "-q", "-m", message, "--author", author, "--", *relative, env=env)
    return _git(root, "rev-parse", "HEAD")


def unstage(root, paths):
    rel = [str(Path(c).resolve().relative_to(Path(root).resolve())) for c in paths]
    try:
        _git(root, "reset", "-q", "--", *rel)
    except GitError:
        pass
