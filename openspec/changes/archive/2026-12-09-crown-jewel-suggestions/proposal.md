# Proposal

## Why

Os potes de ouro (`ontology/crown_jewels.yaml`) são declarados por pessoas, e os caminhos de ataque só terminam neles. Um banco ou bucket importante que ninguém declarou fica invisível nos caminhos, e hoje nada aponta essa lacuna.

O projeto já tem os sinais para apontar candidatos:
- os riscos das unidades de negócio;
- as permissões de escrita no grafo;
- os acessos observados e as tentativas negadas (R26 e R29);
- o nome do recurso.

Este é o R11 do roadmap.

## What Changes

- **Sugestões calculadas, sem modelo de linguagem.** Para cada banco ou bucket que nenhum pote de ouro designa, o sistema junta os sinais que valem e a evidência de cada um:
  - **classificação dos dados:** a propriedade `data_classification` vinda do inventário, quando ela é `restricted`, `confidential` ou `pii`;
  - **risco da unidade de negócio:** um risco aberto de gravidade `high` ou `critical` na unidade do recurso;
  - **muitas identidades com escrita:** pelo menos 2 identidades com `ACCESSES` de nível `write`;
  - **uso observado:** acessos de pelo menos 3 identidades, ou tentativas negadas, nos últimos 30 dias;
  - **nome:** uma das palavras da lista configurada, como `pagamento`, `cartao`, `cliente` e `backup`.

  Os limites e as palavras ficam num arquivo de configuração (`context/crown_jewel_suggestions.yaml`).
- **Ordem e corte:** os candidatos vêm do que tem mais sinais para o que tem menos, com "N de M" quando há corte.
- **A sugestão não vira proposta sozinha.** Uma pessoa com papel de editor abre a sugestão no editor, que já vem com a declaração esboçada. Ela completa o motivo, o dono e o impacto e salva. Isso cria uma proposta de edição comum, com teste, casos e aprovação.

  A evidência da proposta ganha `suggested_by`, com os sinais. O servidor recalcula os sinais na hora de salvar e não confia no que vem da tela.
- **Tela:** na tela de caminhos de ataque, um bloco **Sugestões de potes de ouro** lista os candidatos com os sinais e tem o botão **Propor**.
- **Cenário sintético:**
  - ganha `data_classification` em dois recursos: `pii` no `etiquetas-logistica` e `confidential` no `lake-vendas`;
  - ganha o gabarito das sugestões.

## Capabilities

### New Capabilities
- `crown-jewel-suggestions`: candidatos a pote de ouro calculados a partir dos sinais do grafo e dos fatos, com evidência, que viram proposta de edição só pelas mãos de uma pessoa.

### Modified Capabilities
(nenhuma: a proposta de edição e a revisão ficam como estão)

## Impact

- **Código:**
  - `context/crown_jewel_suggestions.py` e o arquivo de configuração;
  - `portal/api/` (endpoint das sugestões e o `suggestion` ao salvar uma edição);
  - `discovery/edit.py` (o `suggested_by` na evidência);
  - `portal/web/` (bloco na tela de caminhos e editor pré-preenchido);
  - `synthetic/generate.py`.
- **Testes:** os sinais e o gabarito, a ordem e o corte, a proposta com evidência recalculada e a tela.
- **Documentação:** `docs/portal.md`, roadmap e site.
