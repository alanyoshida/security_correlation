# Design: configuração de recursos e histórico (R23, fase 1)

## Context

**O que a carga já sabe fazer.** Um adaptador da COGL (`ontology/adapters/*.yaml`) lê documentos brutos de um índice `raw-<fonte>` e:
- gera um fato por documento (`fact:`), com alvo, ator e campos copiados, só no Elasticsearch. É assim que `ApiCall` e `DataAccess` entram;
- resolve entidades existentes por `normalization` ou `address`;
- desde o R7, cria nós (`create`) com a fonte e os apaga quando a fonte deixa de trazê-los, e lê o fim da validade de uma aresta (`until`) de um campo bruto.

O que um adaptador **não** faz:
- mudar um atributo de um nó que ele não criou;
- decidir a partir de dois documentos, como "aberto no item 1, fechado no item 3".

**O formato do AWS Config.** Um item de configuração (`configurationItem`) traz:
- `resourceType`, `resourceId`, `ARN`, `awsRegion` e `awsAccountId`;
- `configurationItemCaptureTime` e `configurationItemStatus` (`ResourceDiscovered`, `OK`, `ResourceDeleted`);
- `configuration` (o estado inteiro) e `relationships` (por exemplo, a interface de rede ou o load balancer ligado a um security group).

O item guarda o estado, não a diferença. O que mudou sai da comparação com o item anterior do mesmo recurso. O Asset Inventory do GCP tem a mesma forma, com outros nomes.

**O que o R7 deixou.** O adaptador `cloud_exposure` aceita `rule_removed_at`, mas o Cartography só tem o estado atual. No sintético, o gerador escreve o documento de exposição com a data de fim inventada.

**O índice de fatos dos agentes.** `context/toolbox.py` tem a lista fechada de índices da busca livre (`findings`, `incidents`, `risks`, `flows`, `data_access`, `api_calls`). Os fatos dos alvos de uma travessia vêm dos tipos de fatos da ontologia.

## Goals / Non-Goals

**Goals:**
- Trazer o histórico de configuração como fato, com a diferença de cada mudança.
- Pôr no grafo os snapshots e backups, com o período de vida, e a região dos recursos.
- Dar à exposição de nuvem a data de fim, tirada do histórico.
- Fazer tudo nos dados sintéticos, com a resposta esperada.

**Non-Goals:**
- A configuração do provedor de identidade (fase 2 do R23).
- Uma conta real e o ensaio no Moto: o AWS Config do Moto não guarda histórico.
- Quem fez a mudança: isso está nos eventos de API (R9), e o fato de configuração não traz ator.
- Padrões novos de técnica. O mapa de cobertura muda; os padrões ficam para uma change própria, se o mapa mostrar que valem.
- Quem pode ler um snapshot. A permissão sobre o snapshot seria uma aresta `ACCESSES` de outra fonte.

## Decisions

### D1. Um coletor deriva o que depende de mais de um item; os adaptadores ficam declarativos

`context/config_history.py` lê os itens brutos da fonte `aws_config_items` (índice `raw-aws_config_items`, como chegam do AWS Config) e escreve três fontes derivadas, cada uma no seu índice `raw-<fonte>`:
1. **`aws_config`: a diferença de cada item** para o anterior do mesmo recurso, como `change.setting`, `change.before` e `change.after`. Uma mudança em várias configurações vira um documento por configuração;
2. **`cloud_exposure`: os períodos de exposição** (D4);
3. **`config_inventory`: os períodos de vida dos snapshots e backups**, com `created_at` e `deleted_at`.

Onde ele roda:
- **nos dados sintéticos**, o gerador chama o coletor e grava as três fontes derivadas junto com as outras fontes brutas. A carga não muda: as fontes derivadas são fontes como as outras;
- **em dados de fora**, `python -m context.config_history` lê o índice `raw-aws_config_items`, reescreve os índices das três fontes derivadas e reprocessa cada uma com `reload_source`.

A fonte bruta `aws_config_items` não tem adaptador: ela só alimenta o coletor. Os nomes das contas, que o AWS Config não traz, vêm do inventário (os `Scope` de nível conta). Os adaptadores são:
- `aws_config`, que gera os fatos `ConfigChange`;
- `config_inventory`, que cria os snapshots e backups;
- o `cloud_exposure` do R7, que segue sem mudança.

**Alternativa descartada:** ensinar a COGL a comparar documentos. Seria uma linguagem de agregação dentro do adaptador, para um caso que um coletor de poucas linhas resolve e que tem teste próprio.

**Dois ajustes na carga**, vistos na implementação:
- **Ordem das fontes:** as fontes com entidades `create` são carregadas primeiro. Assim, o fato de configuração de um load balancer que o `cloud_exposure` cria encontra o nó.
- **Campos sem índice:** no índice bruto `raw-aws_config_items`, `configuration` e `supplementaryConfiguration` ficam guardados, mas não indexados. O formato deles muda com o tipo de recurso (lista de IDs num item, lista de objetos em outro), e o Elasticsearch recusaria o segundo formato.

### D2. `ConfigChange` só no Elasticsearch, sem ator

O tipo novo segue o modelo de `ApiCall`:
- `storage: facts`, `index: config_changes`, `key: change_id`;
- o ID é o do item mais a configuração (`<resourceId>@<captureTime>#<setting>`);
- campos: `@timestamp`, `cloud.provider`, `cloud.account.id`, `cloud.region`, `config.resource_type`, `config.status`, `change.setting`, `change.before` e `change.after`;
- alvo: o recurso, resolvido pela mesma `normalization` de identidade dos outros adaptadores (`ARN` igual ao ID). Um recurso fora do grafo vira pendência `unmatched`;
- nenhuma aresta (`relationships: []`), como os outros logs.

As configurações que o gerador escreve são poucas e nomeadas, para os testes e o mapa: `logging`, `public_access`, `lifecycle_rules`, `ingress_rules`, `shared_with` e `status`.

### D3. `Snapshot` e `Backup` como `DataStore`

- Os dois são filhos de `DataStore`, porque guardam uma cópia dos dados. Assim, entram nas travessias e nos caminhos de ataque que já tratam bucket e banco, e aparecem nas sugestões de pote de ouro.
- As relações novas são `SNAPSHOT_OF` (`Snapshot` → `Resource`) e `BACKUP_OF` (`Backup` → `Resource`), sem atributos próprios. O período vem de `since` e `until`.
- O adaptador `config_inventory` cria o nó com `create`, lendo `name`, `region`, `environment` e `scope_name`. Ele liga o nó ao recurso copiado e à conta (`LOCATED_IN`). A cascata de dono e unidade de negócio do R7 vale para ele na carga completa.
- O nó fica no grafo depois de apagado, com `until` na aresta, como as outras arestas temporais. Ele só sai quando a fonte deixa de trazê-lo (por exemplo, porque o histórico venceu a retenção).

### D4. Períodos de exposição a partir do security group

Para cada security group, o coletor percorre os itens em ordem de tempo e mantém duas coisas:
- as regras de entrada abertas para `0.0.0.0/0` ou `::/0`, cada uma com porta e protocolo;
- os recursos ligados ao grupo, pelas `relationships`: um load balancer ou uma instância.

Um período começa no primeiro item com a regra aberta e o recurso ligado. Termina no primeiro item seguinte sem um dos dois. Cada período vira um documento de `cloud_exposure` no formato do R7, com `rule_added_at`, `rule_removed_at`, o security group, a regra e o alvo. Um período aberto fica sem fim.

Os dados do recurso exposto (nome do load balancer, tipo, alvo do roteamento, conta, ambiente) vêm do item de configuração mais recente do próprio recurso. Uma regra aberta só para um bloco privado não gera documento.

No sintético, a exposição de nuvem passa a nascer do histórico: o gerador escreve os itens do security group e do load balancer, e o coletor faz o resto. O gabarito continua vindo do grafo em memória do gerador, e o teste confere que os dois batem.

### D5. Região

`region` entra em `Resource` como atributo opcional:
- o inventário sintético passa a trazer a região de cada recurso;
- o `translate.py` do ensaio lê a propriedade `region` que o Cartography já grava;
- os snapshots e backups recebem a região pelo adaptador;
- os fatos trazem `cloud.region`.

Um recurso numa região fora do uso aparece como atributo. Decidir quais regiões são "fora do uso" fica para um padrão, fora desta change.

### D6. Busca dos agentes

- `config_changes` entra na lista fechada da busca livre de fatos (`search_facts_query`).
- Os fatos de uma travessia passam a incluir `ConfigChange` pelo mesmo caminho dos outros tipos de fatos, com os limites e o total ("N de M").
- A relação de fatos `CHANGES` (`ConfigChange` → `Resource`) liga o fato ao recurso nos padrões. O `TRIAGEM-RECURSO` ganha o grupo `configuration_changes`, com as mudanças dos 30 dias anteriores ao horário.
- O resumo de um fato que o agente recebe passa a trazer a configuração, o valor de antes, o de depois e o instante.
- A ontologia que os agentes leem já descreve o tipo novo; não há ferramenta nova.

## Risks / Trade-offs

- **Volume do histórico** → um item por mudança de cada recurso, e só as configurações que mudaram viram fato. Numa conta real, o volume é o do AWS Config. A carga em fluxo (R13) já trata índices grandes.
- **A diferença depende do item anterior** → o primeiro item de um recurso (`ResourceDiscovered`) vira um fato com `change.before` vazio. Um histórico cortado pela retenção começa no meio, e a primeira diferença é contra nada. Isso fica dito na descrição do tipo.
- **Dois caminhos para a mesma exposição** → num ambiente real, o `cloud_exposure` poderia vir do Cartography (estado atual) e do histórico (períodos). Os IDs de aresta seriam diferentes pelo `since`. A regra desta change é uma só: a exposição de nuvem vem do histórico quando ele existe, e o exportador do Cartography fica para quando não existe. O relatório do ensaio registra isso.
- **Snapshot como `DataStore` mexe nas sugestões de pote de ouro** → um snapshot de um banco que é pote de ouro também guarda os dados dele. A sugestão pode passar a listá-lo, e isso é o comportamento certo. Os testes das sugestões são revistos com o cenário novo.
- **Configurações nomeadas pelo coletor** → os nomes (`logging`, `public_access`…) são do projeto, não do AWS Config. O coletor mapeia os caminhos do `configuration` de cada tipo de recurso para esses nomes. Um tipo novo pede uma linha no mapa do coletor.
- **Fonte bruta sem adaptador e a descoberta** → a descoberta trata uma fonte bruta sem adaptador como fonte nova e propõe mapeamentos para ela (é o caso da `source_x`). A `aws_config_items` só alimenta o coletor, então a descoberta precisa pulá-la. A lista das fontes que só alimentam um coletor fica declarada num lugar só, lido pela descoberta e pela carga.
