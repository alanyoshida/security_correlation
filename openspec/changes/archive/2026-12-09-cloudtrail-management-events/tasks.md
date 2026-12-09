## 1. Ontologia e carga

- [x] 1.1 Tipo `ApiCall` (índice `api_calls`), relação `ACTS_ON` e `PERFORMED_BY` aceitando `ApiCall`
- [x] 1.2 `ontology/adapters/cloudtrail_management.yaml`: ator, alvo por `aws.cloudtrail.resources.arn`, ação, serviço, resultado, erro e origem
- [x] 1.3 `context/load.py`: `FACT_ROOTS` e mapeamento; `context/toolbox.py`: índice e campos na busca de fatos

## 2. Cenário sintético e padrões

- [x] 2.1 Eventos de gerenciamento no cenário (`AssumeRole` da `api-checkout-role` na `conciliacao-cross-role`, `CreateAccessKey` do `ana.exemplo`, uma tentativa negada, um `GetCallerIdentity` sem alvo) com gabarito
- [x] 2.2 Saltos `identity_api_calls` no T1078, T1078.004 e TRIAGEM-IDENTIDADE e `assumed_by` no T1199, com o gabarito em `expected_techniques`
- [x] 2.3 Testes: fatos e gabarito, grafo igual, pendências, padrões, busca do agente e contagens de índices

## 3. Bases públicas

- [x] 3.1 `to_ecs.py`: eventos de gerenciamento como fonte `cloudtrail_management`, com descarte só dos sem identidade
- [x] 3.2 `run.py` e relatório: carga do flaws.cloud inteiro, com tempo, fatos, tamanho dos índices, memória e conferência da divisão entre os bancos

## 4. Documentação

- [x] 4.1 `docs/roteiro-investigacao.md`, `docs/portal.md` (busca de fatos), roadmap e site
