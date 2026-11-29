"""Descoberta de ontologia pelo terminal.

  python3 -m discovery descobrir
  python3 -m discovery listar
  python3 -m discovery mostrar <id>
  python3 -m discovery testar <id> [--nome-relacao NOME]
  python3 -m discovery descartar-teste <id>
  python3 -m discovery aprovar <id> --revisor "Nome <email>" [--nome-relacao NOME] [--justificativa TEXTO]
  python3 -m discovery rejeitar <id> --revisor "Nome <email>" --motivo TEXTO
  python3 -m discovery avaliar          (recarrega os bancos locais duas vezes)
"""
import argparse
import json
import sys

import yaml

from discovery import decision as decisao, proposals as propostas, trial as teste
from discovery.evaluate import avaliar
from discovery.discover import descobrir
from discovery.workspace import Espaco


def imprimir(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m discovery", description=__doc__.splitlines()[0])
    p.add_argument("--espaco", default=None, help="raiz com ontologia/ e propostas/ (padrão: o projeto)")
    sub = p.add_subparsers(dest="acao", required=True)
    sub.add_parser("descobrir")
    sub.add_parser("listar")
    for nome in ("mostrar", "descartar-teste"):
        sub.add_parser(nome).add_argument("id")
    t = sub.add_parser("testar")
    t.add_argument("id")
    t.add_argument("--nome-relacao")
    a = sub.add_parser("aprovar")
    a.add_argument("id")
    a.add_argument("--revisor", required=True)
    a.add_argument("--nome-relacao")
    a.add_argument("--justificativa")
    r = sub.add_parser("rejeitar")
    r.add_argument("id")
    r.add_argument("--revisor", required=True)
    r.add_argument("--motivo", required=True)
    sub.add_parser("avaliar")
    args = p.parse_args(argv)
    espaco = Espaco(args.espaco)

    try:
        if args.acao == "descobrir":
            relatorio, geradas = descobrir(espaco)
            for fonte, d in relatorio["fontes"].items():
                print(f"\n{fonte}{'' if d['adaptador'] else ' (sem adaptador)'}")
                for c in d["campos"]:
                    extra = f" {c.get('tipo', '')} {c.get('taxa', '')}".rstrip() + (f" {c['tipos']}" if c.get("tipos") else "")
                    print(f"  {c['campo']:<28} {c['classe']}{extra}")
            print(f"\n{len(geradas)} proposta(s) em {espaco.propostas}; "
                  f"{relatorio['medidas']['segundos']} s, pico de {relatorio['medidas']['memoria_pico_mb']} MB")
        elif args.acao == "listar":
            pend = sorted(espaco.todas("pendentes"), key=propostas.chave_de_ordem)
            for q in pend + espaco.todas("invalidas"):
                em_teste = " [em teste]" if (q.get("teste") or {}).get("ativo") else ""
                print(f"{q['id']}  {q['estado']:<9} {q['resumo']}{em_teste}  impacto={q.get('impacto')}")
        elif args.acao == "mostrar":
            print(yaml.safe_dump(espaco.ler(args.id), allow_unicode=True, sort_keys=False))
        elif args.acao == "testar":
            imprimir(teste.preparar(args.id, espaco, nome_relacao=args.nome_relacao))
        elif args.acao == "descartar-teste":
            imprimir(teste.descartar(args.id, espaco))
        elif args.acao == "aprovar":
            imprimir(decisao.aprovar(args.id, args.revisor, espaco, nome_relacao=args.nome_relacao,
                                     justificativa=args.justificativa))
        elif args.acao == "rejeitar":
            imprimir(decisao.rejeitar(args.id, args.revisor, args.motivo, espaco))
        elif args.acao == "avaliar":
            imprimir(avaliar())
    except (decisao.Recusa, ValueError, KeyError) as erro:
        print(f"recusado: {erro}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
