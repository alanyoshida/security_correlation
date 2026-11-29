# Caminhos antigos e novos

Esta pasta se chamava `experimentos/padroes-semanticos/`. Ela foi renomeada pela change `ontology-language`, que passou as pastas do projeto para inglês. O texto dos protocolos, da pesquisa e do relatório não foi alterado: os caminhos citados neles são os da época.

| Citado nos documentos | Caminho atual |
|---|---|
| `experimentos/padroes-semanticos/` | `experiments/semantic-standards/` |
| `comparacao/` | `comparison/` |
| `ontologia/` (desta pasta) | `ontology/` |
| `resultados/` | `results/` |
| `dados/` (desta pasta, fora do git) | `data/` |
| `ontologia/ontologia.yaml` (do projeto) | `ontology/project-ontology-0.1.0.yaml` (cópia fixa, desta pasta) |
| `descoberta/decisao.py` (do projeto) | `discovery/decision.py` |
| `propostas/pendentes/` (do projeto) | `proposals/pending/` |
| `ontologia/adaptadores/`, `ontologia/padroes/` (do projeto) | `ontology/adapters/`, `ontology/patterns/` |

## Para rodar os scripts de novo

Os scripts leem a ontologia da cópia fixa `ontology/project-ontology-0.1.0.yaml`, que é a versão usada nos três testes. O primeiro teste (`rodar.py`) roda assim.

O terceiro teste (`rodar_extensao.py`) também lê adaptadores, padrões, propostas e o código da descoberta do projeto, que mudaram de formato e de nome depois. Para reproduzi-lo, use o projeto no commit `0c73d45`, por exemplo com `git worktree add ../projeto-0c73d45 0c73d45`.

Os comandos `gen-*` do LinkML dentro de `.venv/` foram instalados no caminho antigo e não funcionam mais. Para usá-los, recrie o ambiente: `python3 -m venv .venv && .venv/bin/pip install linkml==1.12.1 pyshacl rdflib owlrl`.
