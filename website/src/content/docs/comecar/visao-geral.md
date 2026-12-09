---
title: Visão geral
description: O que é o grafo de contexto de segurança, que perguntas ele responde e como as partes do projeto se encaixam.
---

O **Grafo de Contexto de Segurança** recebe um alerta, por exemplo do Google SecOps, e responde numa só passada quatro perguntas:

- de quem é o recurso ou a identidade envolvida;
- o que ela alcança;
- qual código roda ali;
- quais vulnerabilidades, falhas de postura e riscos já se conhecem.

Com isso, um agente de IA propõe um plano de atuação e cita a fonte de cada fato.

## O problema

Correlacionar dados de segurança não é fazer *join* entre índices. É **resolver entidades**: o mesmo recurso aparece com nomes diferentes em cada fonte.

| Fonte | Como ela chama o mesmo workload |
|---|---|
| CSPM | o ARN ou o ID da instância |
| Scanner de vulnerabilidade | o hostname e o IP privado |
| Alerta do SIEM | o IP, num horário |
| Snyk | o nome do projeto e do repositório |

Enquanto cada fonte não aponta para o mesmo identificador, nenhuma consulta correlaciona nada. E o IP sozinho não basta: IPs privados se repetem entre redes e são reatribuídos com o tempo.

## A solução

O trabalho fica dividido em três armazenamentos, e cada um responde a um tipo de pergunta. Por cima deles, uma ontologia pequena serve de contrato comum.

| Pergunta | Onde | O que guarda |
|---|---|---|
| O que aconteceu? | **Google SecOps** | eventos, detecções e atividade, consultados ao vivo |
| Como as coisas se ligam? | **Neo4j** | recursos, identidades, escopos, repositórios, unidades de negócio e permissões |
| O que se sabe sobre cada coisa? | **Elasticsearch** | achados, incidentes, riscos, fluxos de rede e logs de acesso |

A ontologia é escrita em [COGL](/security_correlation/cogl/), uma linguagem própria. Ela define tipos, chaves canônicas e relações, e também os **adaptadores**, que traduzem cada fonte, e os **padrões**, que descrevem como investigar cada técnica do MITRE ATT&CK.

## As partes do projeto

| Parte | O que faz | Onde |
|---|---|---|
| Ontologia | tipos, relações, adaptadores e padrões | `ontology/` |
| COGL | gramáticas, conferência, comando `cogl`, servidor de linguagem e extensão do VS Code | `cogl/` |
| Carga | aplica os adaptadores e grava no Neo4j e no Elasticsearch, conferindo as contagens | `context/load.py` |
| Ferramentas | `resolve_observable`, `traverse`, `search_facts` e os caminhos de ataque | `context/` |
| Descoberta | perfila as fontes e propõe mapeamentos e relações | `discovery/`, `proposals/` |
| Portal | grafo, ontologia, propostas, triagem, caminhos, agente e casos | `portal/` |
| Servidor MCP | as ferramentas para o Claude Code e o Claude Desktop | `incident/` |
| Dados sintéticos | o cenário com um alerta de madrugada e o gabarito de cada técnica | `synthetic/` |
| Especificações | cada mudança como proposta, design, specs e tarefas (OpenSpec) | `openspec/` |

## Princípios

- **Nada se apaga.** Toda aresta guarda a fonte, o início e o fim. Um IP reatribuído ou uma vulnerabilidade corrigida ganha uma data de fim, e assim um incidente antigo pode ser reconstituído no horário em que aconteceu.
- **Estrutura no grafo, eventos no Elasticsearch.** O grafo guarda quem *pode* acessar o quê. Quem *de fato* acessou vem dos logs, buscado pelo ID numa janela de tempo, e não vira aresta.
- **Todo corte vem com o total.** Toda lista limitada mostra "N de M", na tela e nas ferramentas do agente.
- **A ontologia cresce por proposta.** A descoberta sugere, o teste isolado mostra o efeito, e uma pessoa aprova no portal.
- **Dados reais só com aval.** Tudo roda localmente sobre dados sintéticos. O agente envia o resultado das ferramentas para a API do modelo, então dados reais só entram com o aval da segurança.

## Próximos passos

- [Arquitetura](/security_correlation/comecar/arquitetura/): o caminho dos dados, da fonte até a resposta.
- [Primeiros passos](/security_correlation/comecar/primeiros-passos/): suba tudo e rode a primeira investigação.
- [Roteiro de investigação](/security_correlation/projeto/roteiro-investigacao/): uma investigação completa no portal, passo a passo.
