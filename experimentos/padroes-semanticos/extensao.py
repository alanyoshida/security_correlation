"""As três funções medidas no terceiro teste (ver PROTOCOLO-EXTENSAO.md).

  conferir_extensao  valida as anotações do arquivo contra extension.linkml.yaml (X1)
  editar_linkml      acrescenta uma relação aprovada ao arquivo, como texto (X2)
  ler                devolve o dicionário que o código do projeto usa hoje (X3)

ler e editar_linkml usam só PyYAML. conferir_extensao usa o validador do LinkML.
"""
import re

import yaml

from gerar_linkml import classe_rel
from nomes import AQUI, tipo_en

EXTENSAO = AQUI / "ontologia" / "extension.linkml.yaml"
MARCADOR = "  # --- Approved by proposal ---"
INFRA = {"Entity", "Relationship", "GraphRelationship", "FactRelationship", "Container"}
_validador = []


def conferir_extensao(texto):
    """Erros das anotações do arquivo LinkML, conferidas contra o esquema da extensão."""
    from linkml.validator import Validator
    from linkml.validator.plugins import JsonschemaValidationPlugin
    if not _validador:
        _validador.append(Validator(str(EXTENSAO), validation_plugins=[JsonschemaValidationPlugin(closed=True)]))
    esquema, erros = yaml.safe_load(texto), []

    def conferir(onde, anotacoes, classe):
        erros.extend(f"{onde}: {r.message}" for r in _validador[0].iter_results(anotacoes or {}, classe))

    conferir("schema", {k: v.get("value") if isinstance(v, dict) else v
                        for k, v in (esquema.get("annotations") or {}).items()}, "SchemaExtension")
    classes = esquema.get("classes") or {}
    for nome, c in classes.items():
        c = c or {}
        if nome in INFRA:
            continue
        pai, vistos = c.get("is_a"), set()
        while pai in classes and pai not in INFRA and pai not in vistos:
            vistos.add(pai)
            pai = (classes[pai] or {}).get("is_a")
        if pai in ("GraphRelationship", "FactRelationship"):
            alvo = "RelationshipExtension"
        else:
            alvo = "RootTypeExtension" if c.get("is_a") in (None, "Entity") else "ChildTypeExtension"
        conferir(nome, c.get("annotations"), alvo)
    for nome, slot in (esquema.get("slots") or {}).items():
        conferir(f"slot {nome}", (slot or {}).get("annotations"), "SlotExtension")
    return erros


def editar_linkml(texto, relacao, proposta_id):
    """Acrescenta a relação logo abaixo do marcador e sobe a versão menor, sem tocar no resto."""
    if MARCADOR not in texto:
        raise ValueError("o arquivo não tem o marcador '# --- Approved by proposal ---'")

    def lado(tipos):
        faixas = [f"{{range: {tipo_en(t)}}}" for t in tipos]
        return faixas[0] if len(faixas) == 1 else f"{{any_of: [{', '.join(faixas)}]}}"

    descricao = yaml.safe_dump(relacao["descricao"], allow_unicode=True, width=1000).strip().removesuffix("...").strip()
    bloco = (f"  {classe_rel(relacao['nome'])}:\n"
             f"    is_a: GraphRelationship\n"
             f"    title: {relacao['nome']}\n"
             f"    description: {descricao}\n"
             f"    slot_usage:\n"
             f"      subject: {lado(relacao['de'])}\n"
             f"      object: {lado(relacao['para'])}\n"
             f"    annotations: {{storage: Graph, proposal: {proposta_id}}}\n")
    linhas = texto.split("\n")
    i = next(n for n, l in enumerate(linhas) if l == MARCADOR)
    while i + 1 < len(linhas) and linhas[i + 1].startswith("  #"):
        i += 1
    texto = "\n".join(linhas[: i + 1]) + "\n" + bloco + "\n".join(linhas[i + 1:])
    m = re.search(r"^version: (\S+)$", texto, re.M)
    maior, menor, _ = (int(x) for x in m.group(1).split("."))
    nova = f"{maior}.{menor + 1}.0"
    return texto[: m.start(1)] + nova + texto[m.end(1):], nova


def ler(texto):
    """O arquivo LinkML como o dicionário que yaml.safe_load(ontologia.yaml) devolve hoje."""
    s = yaml.safe_load(texto)
    classes, slots, enums = s["classes"], s["slots"], s["enums"]
    pt = {nome: c["title"] for nome, c in classes.items() if c and "title" in c}
    armazenamento = {nome: v["title"] for nome, v in enums["Storage"]["permissible_values"].items()}

    def anot(elemento, chave):
        return (elemento.get("annotations") or {}).get(chave)

    def lado(c, papel):
        uso = c["slot_usage"][papel]
        return [pt[uso["range"]]] if "range" in uso else [pt[x["range"]] for x in uso["any_of"]]

    tipos, relacoes = {}, []
    for nome, c in classes.items():
        if nome not in pt:
            continue
        if c.get("is_a") in ("GraphRelationship", "FactRelationship"):
            atributos = [a["title"] for a in (c.get("attributes") or {}).values()]
            atributos += [slots[k]["title"] for k in c["slot_usage"] if k not in ("subject", "object")]
            extras = {"atributos": atributos, "descricao": c.get("description"), "transitiva": anot(c, "transitive"),
                      "armazenamento": "fatos" if anot(c, "storage") == "Facts" else None,
                      "proposta": anot(c, "proposal")}
            relacoes.append({"nome": pt[nome], "de": lado(c, "subject"), "para": lado(c, "object"),
                             **{k: v for k, v in extras.items() if v}})
        else:
            spec = {"pai": pt.get(c.get("is_a")), "abstrato": c.get("abstract"),
                    "armazenamento": armazenamento.get(anot(c, "storage")), "chave": anot(c, "key_description"),
                    "indice": anot(c, "index"), "descricao": c.get("description")}
            tipos[pt[nome]] = {k: v for k, v in spec.items() if v is not None}
    herdaveis = enums["InheritableAttribute"]
    return {
        "versao": s["version"],
        "armazenamentos": {v["title"]: v["description"] for v in enums["Storage"]["permissible_values"].values()},
        "propriedades_de_aresta": {x["title"]: x["description"] for x in slots.values() if anot(x or {}, "every_edge")},
        "escada_de_correlacao": list(enums["CorrelationStep"]["permissible_values"]),
        "tipos": tipos, "relacoes": relacoes,
        "atributos_herdaveis": {"niveis_de_origem": list(enums["OriginLevel"]["permissible_values"]),
                                "atributos": list(herdaveis["permissible_values"]), "regras": herdaveis["comments"]},
        "definicoes": s["annotations"]["definitions"]["value"],
    }
