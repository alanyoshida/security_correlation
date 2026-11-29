"""Onde ficam a ontologia, os adaptadores e as propostas.

O espaço padrão é a raiz do projeto. Testes e a avaliação usam uma cópia.
"""
from pathlib import Path

import yaml

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent
ESTADOS = ("pendentes", "aprovadas", "rejeitadas", "invalidas")


class Espaco:
    def __init__(self, raiz=None):
        self.raiz = Path(raiz) if raiz else RAIZ_DO_PROJETO
        self.ontologia = self.raiz / "ontologia"
        self.adaptadores = self.ontologia / "adaptadores"
        self.propostas = self.raiz / "propostas"
        self.historico = self.ontologia / "historico.yaml"

    def pasta(self, estado):
        caminho = self.propostas / estado
        caminho.mkdir(parents=True, exist_ok=True)
        return caminho

    def onde_esta(self, id_):
        for estado in ESTADOS:
            caminho = self.propostas / estado / f"{id_}.yaml"
            if caminho.exists():
                return estado, caminho
        return None, None

    def ler(self, id_):
        estado, caminho = self.onde_esta(id_)
        if not caminho:
            raise KeyError(f"proposta {id_} não existe")
        return yaml.safe_load(caminho.read_text(encoding="utf-8"))

    def todas(self, estado):
        pasta = self.propostas / estado
        return [yaml.safe_load(c.read_text(encoding="utf-8")) for c in sorted(pasta.glob("*.yaml"))]


def limites():
    return yaml.safe_load((Path(__file__).resolve().parent / "limites.yaml").read_text(encoding="utf-8"))


def gravar_yaml(caminho, conteudo):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(yaml.safe_dump(conteudo, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
