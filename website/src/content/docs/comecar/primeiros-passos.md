---
title: Primeiros passos
description: Suba o Neo4j e o Elasticsearch, gere o cenário sintético, carregue e rode a primeira investigação, tudo na sua máquina.
---

Tudo roda localmente, e o Neo4j e o Elasticsearch só aceitam conexões de `127.0.0.1`. Os dados são sintéticos: um cenário com um alerta de madrugada, gerado com o gabarito de cada técnica.

## Requisitos

- Docker com Compose
- Python 3.11 ou superior, com o módulo `venv`
- Node.js 20 ou superior, para o portal, a extensão do VS Code e este site

## 1. Configurar

Copie o arquivo de exemplo e preencha `NEO4J_PASSWORD` e `ELASTIC_PASSWORD`, com no mínimo 8 caracteres cada. O `.env` fica fora do git.

```bash
cp .env.example .env
```

Crie o ambiente virtual e instale as dependências. O pacote da linguagem COGL (`cogl/`) é instalado em modo editável:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 2. Subir, gerar e carregar

```bash
docker compose up -d
.venv/bin/python -m synthetic.generate
.venv/bin/python -m context.load
```

A carga substitui o que havia nos dois bancos. Ela termina com `"consistent": true` quando as contagens do Neo4j e do Elasticsearch batem com as dos arquivos. Para reprocessar uma fonte só, use `--source`:

```bash
.venv/bin/python -m context.load --source snyk
```

## 3. Investigar

O alerta do cenário é um IP privado às 03:12. O mesmo IP existe em duas redes, então informe a conta (`--scope`) ou a rede (`--network`):

```bash
.venv/bin/python -m context.investigate --ip 10.20.3.17 --at 2026-11-20T03:12:00Z --scope pagamentos-prod
```

Sem a conta e sem a rede, o comando lista os candidatos. Com `--json`, mostra o resultado bruto.

## 4. Conferir a ontologia

```bash
.venv/bin/cogl validate ontology --lint
.venv/bin/python ontology/validate.py
```

O primeiro comando confere a ontologia, os adaptadores e os padrões. O segundo também confere as propostas da descoberta. Veja o [quick start da COGL](/security_correlation/cogl/quickstart/) para a linguagem.

## 5. Abrir o portal

O portal mostra o grafo, a ontologia, as propostas, a triagem, os caminhos de ataque, o agente e os casos. Ele usa o Keycloak para o login, com três papéis. O passo a passo para subir tudo está em [Portal da ontologia](/security_correlation/projeto/portal/). Depois, siga o [roteiro de investigação](/security_correlation/projeto/roteiro-investigacao/).

## Testar

```bash
.venv/bin/python -m unittest discover -s tests -t .
cd cogl && ../.venv/bin/python -m unittest discover -s tests -p "test_*.py"
```

Os testes que precisam dos bancos carregados são pulados quando eles não estão no ar. A integração contínua roda as mesmas suítes, com o Neo4j e o Elasticsearch como serviços.

## Explorar à mão

- **Neo4j Browser:** `http://127.0.0.1:7474`, usuário `neo4j`.
- **Elasticsearch:** `http://127.0.0.1:9200`, usuário `elastic`. Os índices são `findings`, `incidents`, `risks`, `flows`, `data_access` e um `raw-<fonte>` para cada fonte bruta.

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
