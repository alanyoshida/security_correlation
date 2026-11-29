# COGL, a linguagem da ontologia

A documentação da COGL (Context Ontology Graph Language) fica no site do pacote, em `cogl/docs/`: quick start, conceitos, guias, a referência de cada palavra (gerada das gramáticas), o editor, as diferenças do LinkML e do STIX e as versões.

Para abrir o site localmente, com o ambiente virtual do projeto criado (`docs/spike/ambiente.md`):

```bash
cd cogl && ../.venv/bin/mkdocs serve
```

O site abre em `http://127.0.0.1:8000`. Para gerar os arquivos estáticos em `cogl/site/`, use `../.venv/bin/mkdocs build --strict`.

Este arquivo guarda só o que é história deste projeto: os nomes que mudaram na passagem para a COGL 1.0.

## Nomes antigos

O formato anterior era em português. A correspondência de cada nome de dado (palavras, tipos, relações, propriedades, campos, índices e valores) está em `ontology/grammar/name_map.yaml`, e `python3 -m ontology.migrate` converte arquivos no formato antigo. Pastas, módulos e comandos mudaram assim:

| Antes | Depois |
|---|---|
| `ontologia/ontologia.yaml`, `adaptadores/`, `padroes/` | `ontology/ontology.yaml`, `adapters/`, `patterns/` |
| `ontologia/validar.py` | `ontology/validate.py` |
| `contexto/` | `context/` |
| `descoberta/` | `discovery/` |
| `sintetico/gerar.py` | `synthetic/generate.py` |
| `propostas/pendentes/`, `aprovadas/`, `rejeitadas/`, `invalidas/` | `proposals/pending/`, `approved/`, `rejected/`, `invalid/` |
| `dados/sintetico/` | `data/synthetic/` |
| `experimentos/padroes-semanticos/` | `experiments/semantic-standards/` |
| `python3 -m contexto.carga` | `python3 -m context.load` |
| `python3 -m sintetico.gerar` | `python3 -m synthetic.generate` |
| `python3 -m descoberta <comando>` | `python3 -m discovery <command>` |
