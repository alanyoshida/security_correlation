"""Defeitos plantados no grafo (H3). Cada mutante tem um defeito único, num elemento sorteado.

O grafo é o dicionário {"nos": [...], "arestas": [...]} com os nomes originais em português.
Cada função devolve a lista de mutantes possíveis; o sorteio escolhe até N deles.
"""
import copy
import random
from datetime import datetime, timedelta

from nomes import SEMENTE

POR_CLASSE = 10
FMT = "%Y-%m-%dT%H:%M:%SZ"


def _ancestrais(tipos, nome):
    cadeia = []
    while nome:
        cadeia.append(nome)
        nome = (tipos.get(nome) or {}).get("pai")
    return cadeia


def _aceita(tipos, tipo, permitidos):
    return any(p in _ancestrais(tipos, tipo) for p in permitidos)


def _mais(data, **delta):
    return (datetime.strptime(data, FMT) + timedelta(**delta)).strftime(FMT)


class Fabrica:
    def __init__(self, grafo, onto):
        self.g, self.onto, self.tipos = grafo, onto, onto["tipos"]
        self.rel = {r["nome"]: r for r in onto["relacoes"]}
        self.tipo_de = {n["id"]: n["tipo"] for n in grafo["nos"]}

    def _copia(self):
        return copy.deepcopy(self.g)

    def _com_aresta(self, aresta):
        g = self._copia()
        g["arestas"].append(copy.deepcopy(aresta))
        return g

    def _editar_aresta(self, i, fn):
        g = self._copia()
        fn(g["arestas"][i]["props"])
        return g

    def _editar_no(self, i, fn):
        g = self._copia()
        fn(g["nos"][i])
        return g

    # As arestas de endereço ficam fora das mutações de "aresta nova", para o defeito
    # plantado não criar também uma sobreposição de endereço (D18).
    def _arestas(self, sem_endereco=True, sem_fim=False):
        return [(i, a) for i, a in enumerate(self.g["arestas"])
                if not (sem_endereco and a["rel"] == "TEM_ENDERECO")
                and not (sem_fim and a["props"].get("ate"))]

    # --- defeitos -----------------------------------------------------------
    def D01(self):
        return [lambda i=i: self._editar_no(i, lambda n: n.update(tipo="TipoInexistente"))
                for i in range(len(self.g["nos"]))]

    def D02(self):
        saida = []
        for i, n in enumerate(self.g["nos"]):
            pai = (self.tipos[n["tipo"]] or {}).get("pai")
            # Workload e Cluster ficam fora: RODA_EM exige o tipo exato, e trocar o tipo
            # plantaria um segundo defeito (ponta de relação errada).
            if pai and (self.tipos[pai] or {}).get("abstrato") and n["tipo"] not in ("Workload", "Cluster"):
                saida.append(lambda i=i, pai=pai: self._editar_no(i, lambda n: n.update(tipo=pai)))
        return saida

    def _ponta_errada(self, lado):
        saida = []
        for _, a in self._arestas():
            permitidos = self.rel[a["rel"]][lado]
            for n in self.g["nos"]:
                if not _aceita(self.tipos, n["tipo"], permitidos) and n["tipo"] != "EnderecoRede":
                    saida.append(lambda a=a, n=n: self._com_aresta({**a, lado: n["id"]}))
                    break
        return saida

    def D03(self):
        return self._ponta_errada("de")

    def D04(self):
        return self._ponta_errada("para")

    def D05(self):
        return [lambda a=a: self._com_aresta({**a, "rel": "RELACAO_INEXISTENTE"}) for _, a in self._arestas()]

    def D06(self):
        return [lambda i=i: self._editar_aresta(i, lambda p: p.pop("fonte")) for i, _ in self._arestas(False)]

    def D07(self):
        return [lambda i=i: self._editar_aresta(i, lambda p: p.pop("desde")) for i, _ in self._arestas(False, True)]

    def D08(self):
        return [lambda i=i, a=a: self._editar_aresta(i, lambda p: p.update(ate=_mais(a["props"]["desde"], days=-1)))
                for i, a in self._arestas(True, True)]

    def D09(self):
        return [lambda i=i: self._editar_aresta(i, lambda p: p.update(desde="ontem")) for i, _ in self._arestas(True, True)]

    def D10(self):
        return [lambda a=a: self._com_aresta({**a, "para": "id:que-nao-existe"}) for _, a in self._arestas()]

    def D11(self):
        saida = []
        for i, n in enumerate(self.g["nos"]):
            if n["tipo"] == "Imagem":
                saida.append(lambda i=i: self._editar_no(i, lambda n: n["props"].pop("digest")))
            elif n["tipo"] == "EnderecoRede":
                saida.append(lambda i=i: self._editar_no(i, lambda n: n["props"].pop("rede")))
        return saida

    def D12(self):
        imagens = [(i, n) for i, n in enumerate(self.g["nos"]) if n["tipo"] == "Imagem"]
        return [lambda i=i, o=o: self._editar_no(i, lambda n: n["props"].update(digest=o["props"]["digest"]))
                for i, _ in imagens for _, o in imagens if o is not self.g["nos"][i]]

    def D13(self):
        return [lambda i=i: self._editar_aresta(i, lambda p: p.update(fonte="inferido")) for i, _ in self._arestas(False)]

    def D14(self):
        return [lambda i=i, v=v: self._editar_aresta(i, lambda p: p.update(fonte="inferido", confianca=v))
                for k, (i, _) in enumerate(self._arestas(False)) for v in ([1.7] if k % 2 else [-0.2])]

    def D15(self):
        recursos = [n["id"] for n in self.g["nos"] if _aceita(self.tipos, n["tipo"], ["Recurso"])]
        return [lambda a=a, b=b: self._com_aresta(
            {"de": a, "rel": "AFETA", "para": b, "props": {"fonte": "sintetico", "desde": "2026-01-01T00:00:00Z"}})
            for a, b in zip(recursos, recursos[1:])]

    def D16(self):
        saida = [lambda i=i: self._editar_no(i, lambda n: n["props"].update(nivel="regiao"))
                 for i, n in enumerate(self.g["nos"]) if n["tipo"] == "Escopo"]
        saida += [lambda i=i: self._editar_aresta(i, lambda p: p.update(nivel="total"))
                  for i, a in enumerate(self.g["arestas"]) if a["rel"] == "ACESSA"]
        return saida

    def D17(self):
        def sem(i):
            g = self._copia()
            del g["arestas"][i]
            return g
        return [lambda i=i: sem(i) for i, a in enumerate(self.g["arestas"]) if a["rel"] == "ESTA_EM"]

    def D18(self):
        saida = []
        recursos = sorted({a["de"] for a in self.g["arestas"] if a["rel"] == "TEM_ENDERECO"})
        for a in self.g["arestas"]:
            if a["rel"] == "TEM_ENDERECO":
                outro = next(r for r in recursos if r != a["de"])
                saida.append(lambda a=a, outro=outro: self._com_aresta({**a, "de": outro}))
        return saida

    # --- controles negativos: alterações válidas -----------------------------
    def N1(self):
        usados = {(a["de"], a["para"]) for a in self.g["arestas"] if a["rel"] == "USA_IDENTIDADE"}
        comp = [n["id"] for n in self.g["nos"] if _aceita(self.tipos, n["tipo"], ["Computacao"])]
        idents = [n["id"] for n in self.g["nos"] if n["tipo"] == "IdentidadeDeWorkload"]
        return [lambda c=c, i=i: self._com_aresta(
            {"de": c, "rel": "USA_IDENTIDADE", "para": i,
             "props": {"fonte": "sintetico", "desde": "2026-01-01T00:00:00Z"}})
            for c in comp for i in idents if (c, i) not in usados]

    def N2(self):
        return [lambda i=i, a=a: self._editar_aresta(i, lambda p: p.update(ate=_mais(a["props"]["desde"], days=30)))
                for i, a in self._arestas(True, True)]

    def N3(self):
        abertos = {a["para"] for a in self.g["arestas"] if a["rel"] == "TEM_ENDERECO" and not a["props"].get("ate")}
        return [lambda a=a: self._com_aresta(
            {**a, "props": {**a["props"], "desde": "2027-06-01T00:00:00Z", "ate": "2027-06-02T00:00:00Z"}})
            for a in self.g["arestas"] if a["rel"] == "TEM_ENDERECO" and a["para"] not in abertos]

    def N4(self):
        return [lambda i=i: self._editar_aresta(i, lambda p: p.update(fonte="inferido", confianca=0.8))
                for i, _ in self._arestas(False)]


DEFEITOS = [f"D{i:02d}" for i in range(1, 19)]
NEGATIVOS = ["N1", "N2", "N3", "N4"]


def gerar(grafo, onto, por_classe=POR_CLASSE):
    """[(classe, número, grafo mutado)] em ordem fixa, com sorteio de semente fixa."""
    fabrica = Fabrica(grafo, onto)
    saida = [("N0", 0, grafo)]
    for classe in NEGATIVOS + DEFEITOS:
        candidatos = getattr(fabrica, classe)()
        rng = random.Random(f"{SEMENTE}-{classe}")
        escolhidos = rng.sample(candidatos, min(por_classe, len(candidatos)))
        saida += [(classe, k, fn()) for k, fn in enumerate(escolhidos)]
    return saida
