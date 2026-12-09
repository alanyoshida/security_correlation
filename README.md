<div align="center">

<img src="website/src/assets/logo.svg" width="72" alt="">

# Grafo de Contexto de Segurança

**Do alerta ao plano de resposta, com o contexto inteiro.**

Um grafo que liga recursos, identidades, código, achados e logs de todas as fontes de segurança. Ele responde de quem é o alvo de um alerta, o que ele alcança e o que já se sabe sobre ele. A ontologia é escrita em **COGL**, uma linguagem própria e conferida.

[![tests](https://github.com/alanyoshida/security_correlation/actions/workflows/tests.yml/badge.svg)](https://github.com/alanyoshida/security_correlation/actions/workflows/tests.yml)
[![pages](https://github.com/alanyoshida/security_correlation/actions/workflows/pages.yml/badge.svg)](https://github.com/alanyoshida/security_correlation/actions/workflows/pages.yml)
[![license: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-22d3ee)](LICENSE)
[![site](https://img.shields.io/badge/site-GitHub%20Pages-0ea5e9?logo=github)](https://alanyoshida.github.io/security_correlation/)
[![last commit](https://img.shields.io/github/last-commit/alanyoshida/security_correlation?label=%C3%BAltimo%20commit)](https://github.com/alanyoshida/security_correlation/commits/master)

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Neo4j 5.26](https://img.shields.io/badge/Neo4j-5.26-4581C3?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Elasticsearch 8.19](https://img.shields.io/badge/Elasticsearch-8.19-005571?logo=elasticsearch&logoColor=white)](https://www.elastic.co/elasticsearch)
[![Keycloak 26](https://img.shields.io/badge/Keycloak-26-4D4D4D?logo=keycloak&logoColor=white)](https://www.keycloak.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Claude](https://img.shields.io/badge/agentes-Claude-D97757?logo=anthropic&logoColor=white)](https://www.anthropic.com/claude)
[![Astro Starlight](https://img.shields.io/badge/docs-Astro%20Starlight-BC52EE?logo=astro&logoColor=white)](https://starlight.astro.build/)

[**Site e documentação**](https://alanyoshida.github.io/security_correlation/) ·
[Primeiros passos](https://alanyoshida.github.io/security_correlation/comecar/primeiros-passos/) ·
[Tour pelo portal](https://alanyoshida.github.io/security_correlation/comecar/tour/) ·
[Linguagem COGL](https://alanyoshida.github.io/security_correlation/cogl/) ·
[Roadmap](docs/roadmap.md)

</div>

---

## O problema

Correlacionar dados de segurança não é fazer *join* entre índices. É **resolver entidades**: o mesmo workload aparece como ARN no CSPM, como hostname no scanner, como IP no alerta e como nome de projeto no Snyk. Enquanto cada fonte não aponta para o mesmo identificador, nenhuma consulta correlaciona nada.

## A solução

Três armazenamentos, cada um respondendo a um tipo de pergunta, e uma ontologia pequena por cima como contrato comum:

| Pergunta | Onde | O que guarda |
|---|---|---|
| O que aconteceu? | **Google SecOps** | eventos, detecções e atividade, consultados ao vivo |
| Como as coisas se ligam? | **Neo4j** | recursos, identidades, escopos, repositórios, unidades de negócio e permissões |
| O que se sabe sobre cada coisa? | **Elasticsearch** | achados, incidentes, riscos, fluxos de rede e logs de acesso |

Um agente de IA nunca fala direto com um banco. Ele chama ferramentas de leitura (`resolve_observable`, `traverse`, `search_facts`), sempre com limite e total, segue um padrão por técnica do MITRE ATT&CK e monta um plano citando a fonte de cada fato.

## Arquitetura

```mermaid
flowchart TB
    subgraph fontes["Fontes de segurança"]
        direction LR
        inv["Inventário de cloud"]
        vm["Tenable VM e CS"]
        snyk["Snyk"]
        logs["Logs de acesso a dados"]
        flows["Fluxos de rede"]
    end

    subgraph carga["Carga"]
        direction LR
        raw[("raw-&lt;fonte&gt;")]
        ad["Adaptadores COGL"]
        pend["Pendências"]
        raw --> ad -- "sem entidade" --> pend
    end

    subgraph governanca["Governança da ontologia"]
        direction LR
        disc["Descoberta"] --> prop["Propostas<br/>teste e casos"] -- "aprovada" --> ont["Ontologia COGL"]
    end

    subgraph dados["Armazenamentos"]
        direction LR
        neo[("Neo4j<br/>estrutura e permissão")]
        es[("Elasticsearch<br/>fatos")]
        secops[("Google SecOps<br/>eventos ao vivo")]
    end

    tools["Ferramentas de leitura<br/>resolve_observable · traverse · search_facts"]

    subgraph uso["Quem usa"]
        direction LR
        portal["Portal<br/>FastAPI + React"]
        agent["Agentes Claude"]
        mcp["Servidor MCP"]
    end

    fontes --> raw
    raw -.-> disc
    ont -. "define" .-> ad
    ad -- "entidades e relações" --> neo
    ad -- "fatos com alvo e ator" --> es
    neo --> tools
    es --> tools
    secops --> tools
    tools --> portal
    tools --> agent
    tools --> mcp
```

As fontes brutas ficam em `raw-<fonte>`. Os adaptadores da COGL traduzem cada uma: a estrutura vai para o Neo4j, e os fatos vão para o Elasticsearch, ligados ao grafo pelo ID. O que não corresponde a nada fica nas pendências, em vez de ser descartado. A descoberta propõe mudanças na ontologia, que só valem depois de testadas e aprovadas.

Uma investigação, do alerta à resposta:

```mermaid
sequenceDiagram
    actor A as Analista
    participant P as Portal ou cliente MCP
    participant G as Agente (Claude)
    participant T as Ferramentas de leitura
    participant N as Neo4j
    participant E as Elasticsearch

    A->>P: alerta: observável e instante
    P->>G: pergunta
    G->>T: list_patterns
    G->>T: resolve_observable(IP, rede, instante)
    T->>N: entidade dona do IP naquele instante
    G->>T: traverse(padrão, entidade, instante)
    T->>N: saltos só por arestas válidas no instante
    G->>T: search_facts(IDs alcançados, grupo)
    T->>E: fatos com limite, total e janela
    G-->>P: plano citando a fonte de cada fato
    P->>P: confere cada ID citado contra as respostas
    P-->>A: resposta, evidência e grafo
```

## O que vem pronto

- **Triagem por observável:** IP, identidade, imagem ou recurso, mesmo antes de saber a técnica.
- **Padrões de investigação** em COGL para as técnicas do ATT&CK, cada um com caso de teste e gabarito.
- **Caminhos de ataque**, da internet ao pote de ouro, com movimento lateral e uma nota explicada.
- **Agente de investigação** no portal e **servidor MCP** para o Claude Code e o Claude Desktop.
- **Descoberta da ontologia:** propostas de mapeamentos e relações com evidência, teste isolado e aprovação.
- **Logs de acesso fora do grafo:** quem *pode* acessar fica no Neo4j, e quem *de fato* acessou fica no Elasticsearch.
- **Portal** com o grafo, a ontologia, as propostas, um editor com servidor de linguagem, os casos e a auditoria.

## COGL

A ontologia, os adaptadores de fonte e os padrões de investigação são arquivos YAML numa linguagem especificada, a COGL (Context Ontology Graph Language). Ela tem gramáticas, duas camadas de conferência (forma e significado), o comando `cogl`, um servidor de linguagem e uma extensão do VS Code.

```yaml
relationships:
  - name: ACCESSES            # permissão efetiva: quem pode
    from: [Identity]
    to: [Resource]
  - name: PERFORMED_BY        # quem de fato acessou, só no Elasticsearch
    from: [DataAccess]
    to: [Identity]
    storage: facts
    field: context.actor.id
```

```console
$ .venv/bin/cogl validate ontology --lint
ok: 33 types, 23 relationships, 17 pattern(s), 6 adapter(s)
```

A documentação da linguagem está [no site](https://alanyoshida.github.io/security_correlation/cogl/), e a fonte dela fica em [`cogl/docs/`](cogl/docs/).

## Começar

Requisitos: Docker com Compose, Python 3.11 ou superior e Node.js 20 ou superior.

```bash
cp .env.example .env          # preencha NEO4J_PASSWORD e ELASTIC_PASSWORD
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

docker compose up -d
.venv/bin/python -m synthetic.generate
.venv/bin/python -m context.load

.venv/bin/python -m context.investigate --ip 10.20.3.17 --at 2026-11-20T03:12:00Z --scope pagamentos-prod
```

Tudo roda localmente sobre **dados sintéticos**, com os serviços escutando só em `127.0.0.1`. O agente envia o resultado das ferramentas para a API do modelo, então dados reais só entram com o aval da segurança.

Para subir o portal, veja [`docs/portal.md`](docs/portal.md). Para uma investigação completa, passo a passo, veja [`docs/roteiro-investigacao.md`](docs/roteiro-investigacao.md).

## Testes

```bash
.venv/bin/python -m unittest discover -s tests -t .
cd cogl && ../.venv/bin/python -m unittest discover -s tests -p "test_*.py"
```

A integração contínua roda as duas suítes, com o Neo4j e o Elasticsearch como serviços, e a checagem de tipos do portal.

## Onde está cada coisa

| Caminho | O que é |
|---|---|
| [`ontology/`](ontology/) | ontologia, adaptadores de fonte e padrões de investigação |
| [`cogl/`](cogl/) | pacote da linguagem COGL: gramáticas, conferência, `cogl`, servidor de linguagem, extensão do VS Code |
| [`context/`](context/) | carga, ferramentas de investigação, caminhos de ataque e conferência do grafo |
| [`discovery/`](discovery/), [`proposals/`](proposals/) | descoberta da ontologia e as propostas, por estado |
| [`portal/`](portal/) | API (FastAPI) e front (React) do portal da ontologia |
| [`incident/`](incident/) | servidor MCP de investigação de incidentes |
| [`synthetic/`](synthetic/) | gerador do cenário sintético e do gabarito |
| [`cases/`](cases/) | investigações salvas, rodadas como teste |
| [`openspec/`](openspec/) | especificações e o histórico de cada mudança |
| [`docs/`](docs/) | roteiro, portal, MCP, descoberta, cobertura do ATT&CK e roadmap |
| [`website/`](website/) | o site, em Astro Starlight |

## O site

O site é feito com [Astro Starlight](https://starlight.astro.build) e publicado no GitHub Pages pelo workflow [`pages.yml`](.github/workflows/pages.yml). As páginas da COGL e do projeto continuam com uma fonte só: `cogl/docs/` e `docs/`. Elas são copiadas para o site na hora do build por [`website/scripts/sync-docs.mjs`](website/scripts/sync-docs.mjs).

```bash
cd website
npm install
npm run dev      # http://localhost:4321/security_correlation/
npm run build    # gera website/dist/
```

## Licença

[MIT](LICENSE).
