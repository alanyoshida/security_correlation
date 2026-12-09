## MODIFIED Requirements

### Requirement: Volume do flaws.cloud
O experimento SHALL carregar o flaws.cloud inteiro nos bancos do experimento e registrar no relatório o tempo de carga, o pico de memória, o número de fatos por índice, o tamanho dos índices e o resultado da conferência da divisão entre os bancos.

#### Scenario: Grafo pequeno com fatos grandes
- **WHEN** o flaws.cloud é carregado
- **THEN** o índice `api_calls` tem um fato por evento distinto (as cópias com o mesmo `eventID` contam uma vez), o grafo continua só com as entidades vistas, a conferência da divisão entre os bancos não avisa e o pico de memória do experimento fica abaixo de 2 GB
