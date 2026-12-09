# Design

## Context

Hoje o `load()` de `context/load.py` faz, nesta ordem:
1. `read_source_dir` lê `graph.json`, `incidents.json`, `risks.json`, a planilha e todos os `raw/*.json` com `json.loads`;
2. aplica a cascata e monta o `EntityIndex` a partir do grafo do arquivo;
3. `apply_adapters` aplica cada adaptador à lista inteira da fonte e junta os fatos por índice;
4. completa unidade de negócio e dono (`enrich`), grava o grafo, os potes de ouro e os fluxos;
5. `load_raw` grava os brutos e `load_facts` apaga, recria e grava os índices de fatos.

O `reload_source` lê o índice bruto inteiro com `read_index` e aplica o adaptador de uma vez.

Medidas da segunda fatia do R27: uns 7 KB por documento, e 8,1 GB de pico no flaws.cloud (1,17 milhão de fatos).

## Goals / Non-Goals

**Goals:**
- A memória da carga presa ao tamanho do lote nas fontes de log.
- O mesmo resultado da carga de hoje, conferido pelos testes do cenário.

**Non-Goals:**
- **Os fluxos de rede (`vpc_flow`) continuam lidos inteiros.** O `flows.build` resume as conexões entre recursos sobre todos os registros. Ler em lotes exige guardar esse resumo à parte, e isso cabe na fatia do LANL, junto com a decisão dos destinos externos (R25).
- **O grafo, os incidentes, os riscos e a planilha continuam lidos inteiros.** São pequenos e precisam estar inteiros para a cascata e o índice das entidades.
- **Paralelismo e retomada no meio** ficam de fora.

## Decisions

**1. Ler o array JSON aos pedaços com o `json` da biblioteca padrão.**
- Um leitor lê o arquivo em blocos e usa `JSONDecoder.raw_decode` para tirar um documento por vez do array.
- *Alternativas descartadas:*
  - mudar o formato para JSON Lines, o que mexeria no gerador, no experimento e na descoberta;
  - usar a `ijson`, que é uma dependência nova para algo que o `json` já faz.

**2. Ordem nova da carga: primeiro as entidades, depois as fontes em lotes, depois o grafo.**
- **Antes do laço:** os índices de fatos e de brutos são recriados vazios. Os adaptadores dependem só do `EntityIndex` e da cascata, que vêm do grafo do arquivo, então isso não muda.
- **Para cada fonte com adaptador, lote a lote:**
  - grava os brutos, com `load.order` contínuo entre os lotes;
  - aplica o adaptador;
  - completa unidade de negócio e dono;
  - grava os fatos;
  - guarda as arestas e as pendências.
- **As arestas de adaptador**, como o `USES_IDENTITY` do inventário, vêm de fontes pequenas e são guardadas até a gravação do grafo, como hoje.
- **Os incidentes, os riscos e os fluxos** são gravados como hoje, depois do grafo.
- **As contagens do resumo** somam os lotes. A conferência compara com o `_count` do Elasticsearch, como hoje.

**3. Lote de 5.000 documentos (`RAW_BATCH`).**
- A 7 KB por documento, um lote dá uns 35 MB, e o envio continua quebrado pelo `BULK_BYTES` do `Facts`.
- Os testes usam um lote pequeno para exercitar o corte.

**4. Reprocessar uma fonte: `read_index` vira um gerador de páginas.**
- O `reload_source` aplica o adaptador e grava página a página.
- Quem precisa da lista inteira, como os fluxos, faz `list()` do gerador.

**5. Fonte bruta sem adaptador.** Ela é gravada em lotes no índice bruto, sem passar por adaptador. Os fluxos são a exceção: a fonte é lida inteira para o `flows.build`.

## Risks / Trade-offs

- **Uma carga que falha no meio deixa parte dos fatos gravada.** Hoje a falha também deixa os índices apagados ou pela metade, porque nada é transacional. → A carga continua idempotente: rodar de novo recria tudo.
- **Ordem dos fatos no Elasticsearch.** Os fatos entram por lote e não todos juntos no fim. A ordem não importa para nenhuma consulta, que sempre ordenam por campo.
- **Pendências muito grandes**, como milhões de ARNs desconhecidos, ainda ficariam na memória. → No flaws.cloud são 115. Se crescer, um corte com total, como em outros lugares do projeto.
