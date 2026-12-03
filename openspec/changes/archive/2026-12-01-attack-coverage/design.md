# Design

## Context

- **Padrões de técnica existentes:** `T1071` (comando e controle pela camada de aplicação, fora da matriz IaaS) e `T1078.004` (contas de cloud). Os padrões de triagem e o `CAMINHO-ATAQUE` não são técnicas.
- **O que a ontologia responde:**
  - exposição: `Internet`, `EntryPoint`, `EXPOSES` e `ROUTES_TO`;
  - recursos, contas e hierarquia: `LOCATED_IN` e `CHILD_OF`;
  - identidades e credenciais: `USES_IDENTITY`, `AUTHENTICATES_AS`, `CAN_ASSUME` e `ACCESSES`, com o nível de acesso;
  - imagens e código: `RUNS_IMAGE` e `BUILT_FROM`;
  - conexões de rede: `CONNECTS_TO`, com os fatos `NetworkFlow`;
  - donos e unidades de negócio;
  - os fatos `Finding` (achados, com exploit público), `Incident` e `Risk`.

  Toda aresta tem período (`since` e `until`), então uma mudança de inventário entre duas cargas aparece no grafo.
- **O que a ontologia não tem:**
  - eventos: chamadas de API, logins, processos, leituras de dados;
  - configuração de recursos: logs ligados, gatilhos, MFA;
  - tipos como cofre de segredos, snapshot e backup.
- **A matriz IaaS do ATT&CK v20:** 101 entradas, lidas de `attack.mitre.org/matrices/enterprise/cloud/iaas/` em 2026-12-01.

## Goals / Non-Goals

**Goals:**
- Uma classificação honesta de cada técnica, que mostre o que falta, e não só o que temos.
- Uma prioridade clara de fontes de dados, pelo número de técnicas que cada uma destravaria.
- A conferência automática impede que o mapa e os padrões se desencontrem.

**Non-Goals:**
- Padrões novos (etapa 2).
- Outras matrizes.
- Pontuação de qualidade da cobertura além das três classes.

## Decisions

**1. Três classes, definidas pelo sinal da técnica, e não só pelo contexto.**
- `covered`: o sinal que caracteriza a técnica está nos nossos dados. Exemplos:
  - `T1190`: um recurso exposto com achado de exploit público;
  - `T1048`: um fluxo para um destino externo, com porta, protocolo e volume;
  - `T1552.001`: um achado de segredo no código.
- `context_only`: o grafo responde quem, onde e o que alcança, o que já ajuda a triagem, mas o sinal está num dado que falta. É o caso da maioria das técnicas de cloud: sem os eventos de API, não se vê a chamada, só o que a identidade poderia fazer.
- `needs_data`: sem o dado que falta, o grafo quase não ajuda. É o caso de técnicas de host e de autenticação.

A classificação é conservadora: na dúvida entre duas classes, fica a de menos cobertura, e a nota explica.

**2. O mapa é dado, e a página é gerada.**
`docs/attack-coverage/coverage.yaml` tem três partes:
- `source`: a matriz, a versão, a URL e a data da leitura;
- `data`: o vocabulário dos dados que faltam, com a descrição e o item do roadmap;
- `techniques`: a lista de entradas.

Cada entrada tem:
- `id`, `name`, `tactics` e `matrix` (`iaas` ou `other`);
- `status`;
- `uses`: relações da ontologia;
- `missing`: chaves do vocabulário;
- `patterns`: os padrões que existem;
- `model_gaps`: tipos ou relações que a ontologia não tem;
- `note`, em português.

Os nomes das técnicas ficam em inglês, como no ATT&CK.

`context/attack_coverage.py` lê, confere e gera `docs/cobertura-attack.md`. A página fica em português, como os outros documentos, e `--check` compara o texto gerado com o arquivo, como o `cogl.refdocs --check`.
- *Alternativa:* uma página escrita à mão. Foi descartada porque não daria para conferir nem contar.

**3. Conferência.**
São erros:
- ID repetido;
- uma classe fora das três;
- `missing` fora do vocabulário;
- `covered` com `missing`, ou `context_only` e `needs_data` sem;
- uma relação que não existe na ontologia em vigor;
- um padrão citado que não existe;
- um padrão de técnica (ID no formato `T` mais dígitos) em `ontology/patterns/` sem entrada no mapa;
- uma entrada com padrão como `needs_data`;
- a página desatualizada.

A contagem de 101 entradas da matriz é conferida contra o número declarado em `source`.

**4. O vocabulário e o roadmap.**
| Chave | O que é | Item do roadmap |
|---|---|---|
| `cloud_api_events` | eventos de API do provedor (CloudTrail, Cloud Audit Logs, Activity Log) | R9 |
| `auth_events` | logins, MFA, tokens e eventos do provedor de identidade | R9 |
| `host_telemetry` | processos, comandos e arquivos nos hosts e containers (EDR) | R9 |
| `data_access_logs` | leituras e escritas em buckets e bancos | novo (R22) |
| `resource_config` | configuração e histórico de configuração dos recursos (AWS Config, Asset Inventory): logs ligados, gatilhos, snapshots, backups | novo (R23) |
| `identity_provider_config` | configuração do provedor de identidade: MFA, acesso condicional, federação | novo (R23) |
| `metrics` | uso de CPU, rede e custo | novo (R24) |

Este mapa é o R20. A etapa 2, com os padrões das técnicas cobertas, vira o R21.

## Risks / Trade-offs

- **A classificação é um julgamento:** as notas explicam cada caso, e o mapa muda por commit, com revisão.
- **A matriz muda de versão:** o mapa declara a versão e a contagem; atualizar a versão é uma change própria.
- **"Coberta" não quer dizer que já existe padrão:** a página separa a classe do campo `patterns`.
