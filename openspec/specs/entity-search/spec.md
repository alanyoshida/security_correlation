# entity-search Specification

## Purpose

Acha entidades do grafo por um trecho do ID ou do nome, para a tela Grafo e para as sugestões da travessia, com um custo que não cresce com o grafo inteiro.

## Requirements

### Requirement: O que a busca acha
A busca de entidade SHALL achar as entidades cujo ID ou nome contém o texto, em qualquer posição e sem diferença de maiúsculas. Ela SHALL devolver primeiro os que casam exatamente, depois em ordem de nome e de ID, até o limite, com o total encontrado. Com um tipo, SHALL devolver só as entidades desse tipo. O texto MUST ter pelo menos 2 caracteres.

#### Scenario: Trecho no meio do nome
- **WHEN** a pessoa busca `CHECKOUT`
- **THEN** vêm as entidades com `checkout` no ID ou no nome, como a `api-checkout-role` e o workload `api-checkout`

#### Scenario: Exato primeiro
- **WHEN** a pessoa busca o ID completo de uma entidade que também é trecho do ID de outras
- **THEN** a entidade com o ID exato vem primeiro

#### Scenario: Filtro por tipo e total
- **WHEN** a pessoa busca `pagamentos` com o tipo `Bucket` e limite 1
- **THEN** vem 1 bucket, e o total conta todos os buckets que casam

### Requirement: Busca pelo índice
A busca SHALL ser atendida por índices de texto do Neo4j sobre as chaves de busca de cada entidade, o ID e o nome em minúsculas. Ela MUST NOT ler todos os nós do grafo para responder. A carga SHALL gravar as chaves em todo nó que escreve e SHALL criar os índices.

#### Scenario: Plano da consulta
- **WHEN** a consulta da busca é explicada pelo Neo4j
- **THEN** o plano usa os índices de texto das chaves de busca, e não uma leitura de todos os nós `Entity`

#### Scenario: Nós de todas as origens
- **WHEN** a carga sintética termina
- **THEN** todo nó `Entity` tem as duas chaves de busca, inclusive os potes de ouro e os destinos externos dos fluxos

### Requirement: Chaves de busca fora da tela
As chaves de busca MUST NOT aparecer no detalhe de um nó no portal, nas respostas da API, nem na exportação do grafo.

#### Scenario: Detalhe do nó
- **WHEN** a busca devolve a `api-checkout-role`
- **THEN** as propriedades dela não trazem `search_id` nem `search_name`

### Requirement: Grafo já carregado
Um grafo carregado antes desta mudança SHALL poder ganhar as chaves e os índices sem recarregar, por um comando que também pode rodar de novo sem efeito.

#### Scenario: Grafo sem chaves
- **WHEN** o comando roda sobre um grafo cujos nós não têm as chaves
- **THEN** todos os nós ganham as chaves, os índices existem, e rodar de novo não muda nada
