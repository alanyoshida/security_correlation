# Proposal

## Why

Hoje, cada fonte nova (uma integração do Elastic, um campo renomeado pela Tenable, um inventário interno) só entra na correlação depois que alguém descobre à mão quais campos são IDs, a que tipo da ontologia eles pertencem e que relações entre entidades eles revelam. Com muitas fontes e muito volume, esse trabalho manual vira o gargalo. Além disso, nos dados do spike isso nem aparece, porque os dados já nascem no modelo canônico.

Esta change automatiza a parte mecânica desse trabalho: examinar os dados que já estão no Elastic, comparar os valores com as entidades do grafo e propor mapeamentos e relações. A decisão continua humana. Nenhuma proposta altera a ontologia sem aprovação, e uma proposta aprovada passa a valer nas investigações seguintes sem código novo.

## What Changes

- **Adaptadores declarativos.** A tradução de cada fonte para a ontologia passa a ser um arquivo YAML por fonte em `ontologia/adaptadores/`. O arquivo diz que campo traz o ID do alvo, com que normalização, de que tipo, e que pares de campos viram relações. A carga aplica esses arquivos de forma genérica. É o que permite que uma proposta aprovada tenha efeito sem código novo.
- **Dados brutos no Elastic.** A descoberta lê as fontes no formato de origem, em índices `bruto-<fonte>`, como chegam pelas integrações do Elastic. O gerador sintético passa a produzir versões brutas de Tenable, Snyk e de duas fontes novas, com defeitos e armadilhas plantados.
- **Descoberta de mapeamentos.** Para cada campo de uma fonte, a descoberta calcula a forma e a cardinalidade dos valores e mede quantos casam com IDs de entidades do grafo, por ID exato ou depois de uma normalização declarada. O resultado é uma proposta de mapeamento do campo para um tipo que já existe, ou a marcação de que o campo é ambíguo.
- **Descoberta de relações.** Quando dois campos do mesmo documento apontam para entidades, a descoberta propõe a ligação. Se a ontologia já tem uma relação entre esses tipos, a proposta é só a regra do adaptador. Se não tem, a proposta é uma relação nova, com os tipos de origem e destino e a evidência.
- **Propostas com evidência e aprovação.** Cada proposta é um arquivo com o diff da ontologia e do adaptador, a taxa de casamento, amostras, contraexemplos e o impacto estimado. Quem aprova é uma pessoa. A aprovação é uma função de biblioteca, usada pelo comando e pelo portal (change `portal-de-ontologia`). Aprovar grava os arquivos, sobe a versão da ontologia e faz um commit automático no git com quem aprovou como autor, e a mudança passa a valer na hora. Rejeitar registra o motivo, e a mesma proposta não volta.
- **Teste isolado de proposta.** Antes de aprovar, uma proposta pode ser posta em teste: as arestas e os fatos que ela criaria são gravados marcados como `em_teste`. As ferramentas de investigação ignoram esses dados, a não ser quando recebem o ID daquela proposta. Nada fica visível para as outras investigações antes da aprovação.
- **Integração por fonte.** Depois da aprovação, só a fonte afetada é reprocessada no grafo e nos índices, sem apagar o resto. As arestas criadas por uma regra aprovada levam a fonte, a proposta de origem e a versão da ontologia, o que permite desfazer.
- **Avaliação com gabarito.** São dois testes sobre os dados sintéticos. No primeiro, uma relação e um mapeamento conhecidos são removidos e a descoberta precisa repropô-los. No segundo, uma fonte nova com nomes de campo opacos tem um ID disfarçado e uma relação que a ontologia não tem. Os dois medem acertos e propostas falsas.

Fora do escopo: tipos abstratos novos, tipos novos de observável vindos dos alertas do SecOps, uso de embeddings e semelhança de texto (degraus 3 e 4 da escada de correlação), abertura de PR, e a interface gráfica de revisão e teste, que fica na change `portal-de-ontologia`.

## Capabilities

### New Capabilities

- `adaptadores-de-fonte`: tradução declarativa de cada fonte bruta para tipos, IDs e relações da ontologia, aplicada pela carga sem código por fonte.
- `descoberta-de-mapeamentos`: perfil dos campos de uma fonte e proposta de mapeamento de campo para tipo existente, com taxa de casamento e marcação de ambiguidade.
- `descoberta-de-relacoes`: proposta de ligação entre entidades a partir de campos que coocorrem, distinguindo regra para relação existente de relação nova.
- `propostas-de-ontologia`: formato da proposta com evidência, teste isolado, aprovação e rejeição humana com commit automático, versão da ontologia e integração da mudança aprovada nas cargas e investigações seguintes.

### Modified Capabilities

Nenhuma. O projeto ainda não tem specs publicadas.

## Impact

- **Código novo:** `descoberta/` (perfilar, casar, propor, avaliar, comando), `contexto/adaptar.py`, `ontologia/adaptadores/*.yaml`, e o diretório `propostas/`, versionado no git.
- **Código alterado:**
  - `sintetico/gerar.py` passa a gerar as fontes brutas e o gabarito da descoberta.
  - `contexto/carga.py` passa a carregar os índices `bruto-*`, a aplicar os adaptadores e a reprocessar uma fonte só.
  - `contexto/ferramentas.py` passa a ignorar dados `em_teste` e a aceitar o ID de uma proposta em teste.
  - `ontologia/validar.py` passa a validar adaptadores e propostas.
  - `ontologia/ontologia.yaml` ganha o histórico de versões.
- **Dependências:** nenhuma nova. A sugestão de nome e descrição de relação nova por um LLM fica para depois: esta change deixa o ponto de extensão e usa um nome provisório determinístico, porque os testes precisam ser reproduzíveis.
- **Relação com o spike:** depende do que a etapa 1 de `spike-grafo-de-contexto` deixou pronto e antecipa, com dados sintéticos, as perguntas 10.3 e 10.4 da etapa 2 (se os ativos da Tenable e os projetos do Snyk casam com o grafo).
