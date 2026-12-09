## 1. Leitura em fluxo

- [x] 1.1 Leitor de array JSON aos pedaços (`JSONDecoder.raw_decode`), com teste de documentos e ordem iguais à leitura inteira, incluindo arquivo vazio e documento que cruza o limite do bloco
- [x] 1.2 `read_index` como gerador de páginas; quem precisa da lista inteira (fluxos) usa `list()`

## 2. Carga em lotes

- [x] 2.1 `load()` na ordem nova: índices recriados, fontes com adaptador em lotes de `RAW_BATCH` (brutos, adaptador, enriquecimento, fatos), arestas e pendências guardadas, grafo depois
- [x] 2.2 Fontes sem adaptador gravadas em lotes; `vpc_flow` lida inteira para o `flows.build`
- [x] 2.3 `reload_source` página a página
- [x] 2.4 Testes: cenário sintético com lote pequeno dá as mesmas contagens, pendências e gabaritos; o lote nunca passa do tamanho; reprocessar uma fonte dá o mesmo número de fatos

## 3. Medida e documentação

- [x] 3.1 Rodar o flaws.cloud inteiro e registrar no relatório o pico de memória antes (8,1 GB) e depois
- [x] 3.2 Roadmap: juntar o R30 ao R13; site
