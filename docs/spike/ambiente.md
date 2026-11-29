# Ambiente do experimento

Tudo roda localmente. O Neo4j e o Elasticsearch só aceitam conexões de `127.0.0.1`.

## Requisitos

- Docker com Compose
- Python 3.11 ou superior com o pacote `pyyaml`

## Primeira vez

Copie o arquivo de exemplo e defina as duas senhas (mínimo de 8 caracteres):

```bash
cp .env.example .env
```

Edite `.env` e preencha `NEO4J_PASSWORD` e `ELASTIC_PASSWORD`. O arquivo `.env` está fora do git.

## Subir, gerar, carregar

```bash
docker compose up -d
```

```bash
python3 -m sintetico.gerar
```

```bash
python3 -m contexto.carga
```

A carga substitui o que havia nos dois bancos e termina com `"confere": true` quando as contagens do Neo4j e do Elasticsearch batem com as dos arquivos.

Cada fonte bruta vai para o índice `bruto-<fonte>`. As que têm adaptador em `ontologia/adaptadores/` viram achados e arestas. Para reprocessar uma fonte só, sem apagar as outras:

```bash
python3 -m contexto.carga --fonte snyk
```

`--ontologia DIR` usa outra cópia da ontologia e dos adaptadores, por exemplo para testar uma mudança sem tocar na do projeto.

## Investigar

```bash
python3 -m contexto.investigar --ip 10.20.3.17 --quando 2026-11-20T03:12:00Z --escopo pagamentos-prod
```

Em vez da conta, dá para informar a rede com `--rede vpc-pagamentos-prod`. Sem nenhum dos dois, este IP é ambíguo (existe em duas redes) e o comando lista os candidatos. Use `--json` para ver o resultado bruto.

## Testar

```bash
python3 ontologia/validar.py
```

```bash
python3 -m unittest discover -s tests -t .
```

Os testes de `tests/test_cenario.py` precisam dos bancos no ar e carregados; se não estiverem, são pulados.

## Explorar à mão

- Neo4j Browser: `http://127.0.0.1:7474`, usuário `neo4j`.
- Elasticsearch: `http://127.0.0.1:9200`, usuário `elastic`. Índices `achados`, `incidentes`, `riscos` e um `bruto-<fonte>` por fonte bruta.

Uma consulta para ver o caminho do cenário no Neo4j Browser:

```cypher
MATCH p = (:EnderecoRede {id: 'vpc-pagamentos-prod/10.20.3.17'})<-[:TEM_ENDERECO]-(r:Recurso)-[*1..2]->()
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
| `ontologia/ontologia.yaml` | tipos, chaves, relações e regras |
| `ontologia/padroes/` | padrões de investigação por técnica ATT&CK |
| `ontologia/validar.py` | validador da ontologia e dos padrões |
| `sintetico/gerar.py` | gerador dos dados sintéticos |
| `contexto/cascata.py` | resolução de dono e BU em cascata |
| `ontologia/adaptadores/` | tradução de cada fonte bruta para a ontologia |
| `ontologia/normalizacoes.py` | normalizações que os adaptadores podem usar |
| `contexto/adaptar.py` | aplica um adaptador aos documentos brutos |
| `contexto/carga.py` | carga completa e reprocessamento de uma fonte |
| `contexto/ferramentas.py` | `resolver_observavel`, `percorrer`, `buscar_fatos` |
| `contexto/investigar.py` | comando de investigação e relatório |
| `descoberta/` | descoberta de ontologia, teste isolado, aprovação e avaliação (ver `docs/descoberta.md`) |
| `propostas/` | propostas da descoberta, por estado (pendentes, aprovadas, rejeitadas, inválidas) |
