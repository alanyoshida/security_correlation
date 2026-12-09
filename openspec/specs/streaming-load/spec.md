# streaming-load Specification

## Purpose

Manter a memória da carga presa ao tamanho de um lote, e não ao tamanho das fontes brutas, para que logs grandes, como o CloudTrail da empresa, caibam na máquina que carrega.

## Requirements

### Requirement: Fonte bruta lida em fluxo
A carga SHALL ler o arquivo de cada fonte bruta um documento por vez e SHALL gravar os brutos, aplicar o adaptador e gravar os fatos em lotes de tamanho fixo. Ela MUST NOT montar na memória a lista inteira dos documentos de uma fonte.

#### Scenario: Arquivo maior que o lote
- **WHEN** a carga lê uma fonte com mais documentos que o tamanho do lote
- **THEN** os documentos chegam ao adaptador em lotes, e nenhum lote passa do tamanho fixo

#### Scenario: Array JSON lido aos pedaços
- **WHEN** a carga lê um arquivo de fonte bruta (um array JSON)
- **THEN** ela devolve os mesmos documentos, na mesma ordem, que a leitura do arquivo inteiro

### Requirement: Mesmo resultado da carga inteira
A carga em lotes SHALL gravar os mesmos nós, arestas, fatos e pendências que a carga que lia tudo, e o resumo SHALL ter as mesmas contagens e a mesma conferência.

#### Scenario: Cenário sintético
- **WHEN** a carga roda sobre o cenário sintético com um lote menor que as fontes
- **THEN** as contagens de nós, arestas e documentos por índice, as pendências e os gabaritos são os mesmos, e a carga fica consistente

### Requirement: Reprocessar uma fonte em lotes
O reprocessamento de uma fonte SHALL ler o índice bruto em páginas e SHALL adaptar e gravar cada página, sem montar na memória todos os documentos da fonte.

#### Scenario: Reprocessar uma fonte de log
- **WHEN** o reprocessamento roda sobre o `cloudtrail_management`
- **THEN** o número de fatos e de arestas é o mesmo da carga, e o grafo não muda
