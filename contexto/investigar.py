"""Investiga um observável seguindo um padrão ATT&CK e imprime o relatório.

O relatório é montado por código, sem modelo de linguagem: ele mostra o
contexto que o agente receberia, com a fonte e o nível de origem de cada fato.

Uso:
  python3 -m contexto.investigar --ip 10.20.3.17 --quando 2026-11-20T03:12:00Z --escopo pagamentos-prod
"""
import argparse
import json
import sys

from contexto.armazenamentos import Fatos, Grafo
from contexto.ferramentas import buscar_fatos, percorrer, resolver_observavel
from ontologia import validar

PROPRIEDADES_OMITIDAS = {"id", "tipo", "nome", "sintetico", "valor", "escopo_nome"}


def investigar(valor, quando, escopo=None, rede=None, tecnica="T1071", grafo=None, fatos=None, proposta=None):
    """Devolve um dicionário com candidatos, travessia, fatos e contagem de consultas."""
    onto = validar.carregar_ontologia()
    padrao = validar.carregar_padrao(tecnica)
    grafo, fatos = grafo or Grafo(), fatos or Fatos()

    candidatos = resolver_observavel(grafo, padrao["parte_de"], valor, quando, escopo, rede, proposta)
    saida = {"tecnica": tecnica, "padrao": padrao, "observavel": valor, "quando": quando,
             "escopo": escopo, "rede": rede, "candidatos": candidatos, "travessia": {}, "fatos": {}}
    if len(candidatos) == 1:
        # Um endereço é único na sua rede, então a travessia parte dele e o filtro
        # de horário escolhe o recurso. Para os outros tipos, parte da própria entidade.
        inicio = [candidatos[0].get("endereco") or candidatos[0]["id"]]
        saida["travessia"] = percorrer(grafo, padrao, inicio, quando, proposta=proposta)
        saida["fatos"] = buscar_fatos(fatos, onto, padrao, saida["travessia"], proposta=proposta)
    saida["consultas"] = {"grafo": grafo.consultas, "elasticsearch": fatos.consultas}
    return saida


def _detalhes(props):
    return ", ".join(f"{k}: {v}" for k, v in sorted(props.items())
                     if k not in PROPRIEDADES_OMITIDAS and v is not None)


def _linha_do_no(linha):
    no, aresta = linha["no"], linha["aresta"]
    partes = [f"**{no.get('nome') or no['id']}** ({no['tipo']})"]
    if _detalhes(no):
        partes.append(_detalhes(no))
    origem = [f"fonte: {aresta.get('fonte')}"]
    for chave in ("nivel", "nivel_de_origem", "pod", "rede"):
        if aresta.get(chave):
            origem.append(f"{chave.replace('_', ' ')}: {aresta[chave]}")
    if aresta.get("ate") or aresta.get("pod"):
        origem.append(f"vigente de {aresta.get('desde')} até {aresta.get('ate') or 'agora'}")
    if linha["profundidade"] > 1:
        origem.append(f"a {linha['profundidade']} saltos")
    return f"- {' · '.join(partes)}\n  `{no['id']}`\n  _{'; '.join(origem)}_"


def _linha_do_fato(doc):
    c = doc["contexto"]
    if c["tipo"] == "Incidente":
        return (f"- **{c['id']}** {doc['titulo']} ({doc['tecnica']}, {doc['@timestamp'][:10]})\n"
                f"  Resolução: {doc['resolucao']}")
    if c["tipo"] == "Risco":
        return f"- **{c['id']}** {doc['titulo']} (severidade {doc['severidade']})"
    extras = [doc["vulnerability"]["severity"], doc["event"]["dataset"]]
    if doc["vulnerability"].get("id"):
        extras.append(doc["vulnerability"]["id"])
    if c.get("exploit_publico"):
        extras.append("exploit público")
    if c.get("corrigido_na_versao"):
        extras.append(f"corrigido na versão {c['corrigido_na_versao']}")
    return f"- **{c['id']}** {doc['titulo']} ({', '.join(extras)})\n  alvo: {c['alvo'].get('nome')}"


def relatorio(r):
    padrao = r["padrao"]
    linhas = [f"# Investigação {r['tecnica']}: {padrao['nome']}", "",
              f"Observável: `{r['observavel']}` em {r['quando']}"
              + (f", escopo informado: {r['escopo']}" if r["escopo"] else "")
              + (f", rede informada: {r['rede']}" if r["rede"] else ""), ""]
    if not r["candidatos"]:
        linhas += ["**Nenhuma entidade encontrada para este observável neste horário.**",
                   "Próximo passo: conferir o horário do alerta ou consultar os logs de rede."]
        return "\n".join(linhas)
    if len(r["candidatos"]) > 1:
        linhas += ["**Observável ambíguo.** Mais de um recurso tinha este valor no horário. "
                   "Informe o escopo (`--escopo`) ou a rede (`--rede`) do alerta para continuar.", ""]
        for c in r["candidatos"]:
            linhas.append(f"- **{c['nome']}** ({c['tipo']}) em {c.get('escopo')} [{c.get('cloud')}], "
                          f"rede {c.get('rede')}\n  `{c['id']}`")
        return "\n".join(linhas)

    if r["candidatos"][0].get("rede"):
        linhas += [f"Endereço resolvido na rede `{r['candidatos'][0]['rede']}`.", ""]
    lacunas = []
    linhas += ["## Travessia no grafo", ""]
    for salto in padrao["saltos"]:
        achou = r["travessia"].get(salto["id"], [])
        linhas.append(f"### {salto['pergunta']}")
        if achou:
            linhas += [_linha_do_no(l) for l in achou]
            for l in achou:
                nivel = l["aresta"].get("nivel_de_origem")
                # Projeto ou conta é o nível em que a planilha é confiável; acima disso é palpite.
                if nivel in ("agrupador", "organizacao"):
                    lacunas.append(f"{salto['id']}: resposta herdada do nível '{nivel}', confirmar.")
        else:
            linhas.append("- nada encontrado")
            lacunas.append(f"{salto['id']}: sem resposta no grafo ({salto['pergunta']})")
        linhas.append("")

    linhas += ["## Fatos no Elasticsearch", ""]
    for fato in padrao.get("fatos") or []:
        docs = r["fatos"].get(fato["id"], [])
        linhas.append(f"### {fato['id'].replace('_', ' ')} ({len(docs)})")
        linhas += [_linha_do_fato(d) for d in docs] or ["- nenhum"]
        linhas.append("")

    linhas += ["## Lacunas e ressalvas", ""]
    linhas += [f"- {l}" for l in lacunas] or ["- nenhuma"]
    linhas += ["", "## A consultar ao vivo no SecOps", ""]
    linhas += [f"- {a}" for a in padrao.get("atividade") or []]
    linhas += ["", f"_Consultas: {r['consultas']['grafo']} ao grafo, "
                   f"{r['consultas']['elasticsearch']} ao Elasticsearch._"]
    return "\n".join(linhas)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ip", required=True)
    p.add_argument("--quando", required=True, help="instante em UTC, como 2026-11-20T03:12:00Z")
    p.add_argument("--escopo", help="nome ou id da conta ou projeto do alerta, para desambiguar")
    p.add_argument("--rede", help="rede (VPC, VNet) do endereço, para desambiguar")
    p.add_argument("--tecnica", default="T1071")
    p.add_argument("--proposta", help="ID de uma proposta em teste, para ver o resultado com ela")
    p.add_argument("--json", action="store_true", help="imprime o resultado bruto em JSON")
    args = p.parse_args()
    r = investigar(args.ip, args.quando, escopo=args.escopo, rede=args.rede, tecnica=args.tecnica,
                   proposta=args.proposta)
    print(json.dumps(r, ensure_ascii=False, indent=1) if args.json else relatorio(r))
    return 0 if len(r["candidatos"]) == 1 else 2


if __name__ == "__main__":
    sys.exit(main())
