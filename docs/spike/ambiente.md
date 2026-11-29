# Ambiente do experimento

Tudo roda localmente. O Neo4j e o Elasticsearch só aceitam conexões de `127.0.0.1`.

## Requisitos

- Docker com Compose
- Python 3.11 ou superior, com o módulo `venv`
- Node.js 20 ou superior, só para empacotar a extensão do VS Code

## Primeira vez

Copie o arquivo de exemplo e defina as duas senhas (mínimo de 8 caracteres):

```bash
cp .env.example .env
```

Edite `.env` e preencha `NEO4J_PASSWORD` e `ELASTIC_PASSWORD`. O arquivo `.env` está fora do git.

Crie o ambiente virtual e instale as dependências, incluindo o pacote da linguagem (`cogl/`) em modo editável:

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

Os comandos abaixo usam `.venv/bin/python`. Ativar o ambiente com `source .venv/bin/activate` também funciona.

## Subir, gerar, carregar

```bash
docker compose up -d
```

```bash
.venv/bin/python -m synthetic.generate
```

```bash
.venv/bin/python -m context.load
```

A carga substitui o que havia nos dois bancos e termina com `"consistent": true` quando as contagens do Neo4j e do Elasticsearch batem com as dos arquivos.

Cada fonte bruta vai para o índice `raw-<fonte>`. As que têm adaptador em `ontology/adapters/` viram achados e arestas. Para reprocessar uma fonte só, sem apagar as outras:

```bash
.venv/bin/python -m context.load --source snyk
```

`--ontology DIR` usa outra cópia da ontologia e dos adaptadores, por exemplo para testar uma mudança sem tocar na do projeto.

## Investigar

```bash
.venv/bin/python -m context.investigate --ip 10.20.3.17 --at 2026-11-20T03:12:00Z --scope pagamentos-prod
```

Em vez da conta, dá para informar a rede com `--network vpc-pagamentos-prod`. Sem nenhum dos dois, este IP é ambíguo (existe em duas redes) e o comando lista os candidatos. Use `--json` para ver o resultado bruto.

## Testar

```bash
.venv/bin/python ontology/validate.py
```

```bash
.venv/bin/python -m unittest discover -s tests -t .
```

Os testes de `tests/test_scenario.py` precisam dos bancos no ar e carregados; se não estiverem, são pulados.

## Explorar à mão

- Neo4j Browser: `http://127.0.0.1:7474`, usuário `neo4j`.
- Elasticsearch: `http://127.0.0.1:9200`, usuário `elastic`. Índices `findings`, `incidents`, `risks` e um `raw-<fonte>` por fonte bruta.

Uma consulta para ver o caminho do cenário no Neo4j Browser:

```cypher
MATCH p = (:NetworkAddress {id: 'vpc-pagamentos-prod/10.20.3.17'})<-[:HAS_ADDRESS]-(r:Resource)-[*1..2]->()
RETURN p LIMIT 100
```

## Desligar

```bash
docker compose down
```

Para apagar também os dados dos bancos, acrescente `-v`.

## Problema conhecido: disco cheio

Com o disco da máquina acima de 90% de uso, o Elasticsearch recusa criar índices, inclusive o índice interno de segurança, e o login falha com erro 401 mesmo com a senha certa. O `docker-compose.yml` já troca os limites para valores absolutos (menos de 5 GB livres) para evitar isso em máquinas de desenvolvimento.

## Onde está cada coisa

| Caminho | O que é |
|---|---|
| `ontology/ontology.yaml` | tipos, chaves, relações e regras |
| `ontology/patterns/` | padrões de investigação por técnica ATT&CK |
| `ontology/validate.py` | validação da pasta da ontologia do projeto, mais as propostas |
| `cogl/` | pacote da linguagem COGL: gramáticas, leitor, modelo, checagens, verificador do grafo, comando `cogl`, servidor de linguagem, extensão do VS Code e site de documentação |
| `synthetic/generate.py` | gerador dos dados sintéticos |
| `context/cascade.py` | resolução de dono e BU em cascata |
| `ontology/adapters/` | tradução de cada fonte bruta para a ontologia |
| `cogl/src/cogl/normalizations.py` | normalizações que os adaptadores podem usar |
| `context/adapt.py` | aplica um adaptador aos documentos brutos |
| `context/load.py` | carga completa e reprocessamento de uma fonte |
| `context/tools.py` | `resolve_observable`, `traverse`, `search_facts` |
| `context/investigate.py` | comando de investigação e relatório |
| `context/verify.py` | conferência do grafo carregado no Neo4j contra a ontologia |
| `context/export_graph.py` | exporta o grafo do Neo4j para o JSON que `cogl verify` lê |
| `discovery/` | descoberta de ontologia, teste isolado, aprovação e avaliação (ver `docs/descoberta.md`) |
| `proposals/` | propostas da descoberta, por estado (`pending`, `approved`, `rejected`, `invalid`) |
