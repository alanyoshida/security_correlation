# Proposal

## Why

A carga (`context/load.py`) lê cada fonte bruta inteira para a memória e só depois adapta e grava. Isso custa uns 7 KB por documento.

Já houve dois avisos:
- **Volume sintético (relatório de volume, problema 7):** 1,7 GB de pico na escala de 1.000.
- **Log real (R27, segunda fatia):** o flaws.cloud, com 1,17 milhão de chamadas, precisou de 8,1 GB e parou com 6 GB de limite.

O CloudTrail da empresa cresce todo dia, então a carga como está não aguenta os dados reais.

Este é o R13 do roadmap. O R30, criado na segunda fatia do R27, repete o R13 e é juntado a ele.

## What Changes

- **Leitura da fonte bruta em fluxo.** A carga lê o arquivo de cada fonte um documento por vez, sem montar a lista inteira. O formato dos arquivos não muda: continua um array JSON.
- **Adaptar e gravar em lotes.** Para cada lote de documentos de uma fonte, a carga:
  - grava os brutos no índice `raw-<fonte>`;
  - aplica o adaptador;
  - completa unidade de negócio e dono;
  - grava os fatos.

  A memória fica presa ao tamanho do lote, mais o índice das entidades, que é pequeno.
- **Reprocessar uma fonte (`--source`) também em lotes.** O índice bruto é lido em páginas, e cada página é adaptada e gravada.
- **Resultado igual.** O que a carga grava (nós, arestas, fatos, pendências, resumo e conferência) é o mesmo de antes. O que muda é só o pico de memória.
- **Medida:** o experimento das bases públicas volta a carregar o flaws.cloud inteiro e registra o pico de memória antes e depois.
- **Roadmap:** o R30 é juntado ao R13.

## Capabilities

### New Capabilities
- `streaming-load`: a carga lê e grava as fontes brutas em lotes, com a memória presa ao tamanho do lote.

### Modified Capabilities
- `public-datasets`: a medida do flaws.cloud inclui o pico de memória, que deve ficar abaixo de 2 GB.

## Impact

- **Código:** `context/load.py` (leitura, carga dos brutos, adaptadores e `reload_source`). Os adaptadores (`context/adapt.py`) não mudam: já aplicam a uma lista de documentos.
- **Experimento:** `experiments/public-datasets/` (relatório).
- **Testes:** a leitura em fluxo, o resultado igual no cenário sintético e a carga com lote pequeno.
- **Documentação:** relatório das bases públicas, roadmap (R13 e R30) e site.
