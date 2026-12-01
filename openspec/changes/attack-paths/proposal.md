# Proposal

## Why

Na triagem com o agente, ele apontou sozinho duas lacunas da ontologia:

- não há como saber se um recurso está exposto à internet;
- nada diz o que é mais importante proteger.

Sem isso, um alerta num recurso que leva a um banco de dados de cartão tem o mesmo peso que um alerta num recurso isolado. O grafo já tem o resto do caminho:

- os recursos e as identidades que eles usam;
- as identidades que elas conseguem assumir;
- o que cada identidade alcança;
- os achados com severidade e `public_exploit`.

Faltam a porta de entrada e o destino.

## What Changes

- **Exposição à internet.** A ontologia ganha:
  - o tipo `Internet`, com um único nó, que representa a origem externa;
  - o tipo `EntryPoint`: load balancer, ingress, API gateway ou IP público;
  - a relação `EXPOSES` (de `Internet` para `EntryPoint`, `Compute` ou `DataStore`), com porta, protocolo, a regra que abre a exposição e `since/until`;
  - a relação `ROUTES_TO` (de `EntryPoint` para `Compute`).

  Os dados sintéticos ganham exposições: o `api-checkout` atrás de um load balancer, um IP público na VM bastion e o bucket público que o CSPM já aponta.
- **Potes de ouro declarados.** A ontologia ganha:
  - o tipo `CrownJewel`, com nome, motivo, impacto (confidencialidade, integridade ou disponibilidade) e dono;
  - a relação `DESIGNATES`, de `CrownJewel` para `Resource`.

  As declarações ficam no arquivo versionado `ontology/crown_jewels.yaml`. Ele muda só por proposta de edição: teste, casos e aprovação, como os padrões. A carga cria os nós e as arestas a partir do arquivo e acusa um alvo que não existe no grafo.
- **Caminhos de ataque.** O padrão `CAMINHO-ATAQUE` começa na `Internet` e anda pela exposição, pelo roteamento, pela identidade, pelo `CAN_ASSUME` e pelo `ACCESSES` até um recurso designado. Um módulo novo:
  - remonta cada caminho a partir da travessia;
  - marca cada recurso do caminho como explorável ou não, pelos achados abertos dele, da imagem e do repositório;
  - dá uma nota a cada caminho: exposição × explorabilidade × impacto × nível de acesso.

  Os pesos ficam num arquivo de configuração.
- **Portal.** Uma tela nova, "Caminhos de ataque", mostra:
  - os caminhos ordenados pela nota, cada um como cadeia e como grafo, com o motivo da nota;
  - um filtro por pote de ouro, pelo horário e pela proposta em teste;
  - os potes de ouro declarados.
- **Triagem.** A triagem do alerta passa a trazer os caminhos de ataque que passam pelo recurso. O cálculo é do servidor, e o agente ganha uma ferramenta somente leitura para consultá-los.

Fora do escopo:

- adaptadores de fontes reais de exposição (Cartography, regras de security group do CSPM, ingress do Kubernetes). Esta mudança modela e carrega a exposição dos dados sintéticos, e os adaptadores reais vêm por fonte depois;
- caminhos que passam por movimento lateral de rede (um recurso fala com outro pela rede), porque a ontologia não tem fluxos de rede;
- inferir potes de ouro automaticamente;
- expor os caminhos no servidor MCP.

## Capabilities

### New Capabilities

- `internet-exposure`: como a exposição de um recurso à internet é representada, carregada e consultada.
- `crown-jewels`: a declaração versionada do que é mais importante proteger, como ela muda e como entra no grafo.
- `attack-paths`: os caminhos da internet até os potes de ouro, a explorabilidade, a nota, a tela do portal e o uso na triagem.

### Modified Capabilities

- `ontology-editor`: o editor e as propostas de edição passam a aceitar `crown_jewels.yaml`, além de `ontology.yaml` e dos padrões.

## Impact

- **Ontologia:** `ontology.yaml` ganha três tipos (`Internet`, `EntryPoint`, `CrownJewel`) e três relações (`EXPOSES`, `ROUTES_TO`, `DESIGNATES`). Entra também o padrão novo `CAMINHO-ATAQUE` e o arquivo `crown_jewels.yaml`, com uma gramática registrada pelo projeto.
- **Dados sintéticos:** `synthetic/generate.py` gera as exposições e a resposta esperada dos caminhos.
- **Carga:** `context/load.py` lê `crown_jewels.yaml` e acusa os alvos que não existem.
- **Código novo:** `context/attack_paths.py` monta os caminhos, avalia a explorabilidade e dá a nota.
- **Proposta de edição:** `discovery/edit.py` passa a aceitar `crown_jewels.yaml` como arquivo editável.
- **Portal:**
  - endpoint novo `GET /api/attack-paths`;
  - tela nova "Caminhos de ataque";
  - a triagem e o `Toolbox` ganham a ferramenta `attack_paths`.
- **Testes:**
  - integrados nos dados sintéticos: o caminho esperado `Internet → lb → api-checkout → api-checkout-role → db-pagamentos` aparece e é o de nota mais alta;
  - unitários da nota;
  - do editor com `crown_jewels.yaml`;
  - da tela.
- **Sem dados reais.** Nada sai da máquina, exceto pela triagem com o agente, que já tem esse aviso.
