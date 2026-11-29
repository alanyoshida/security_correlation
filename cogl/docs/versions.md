# Versões

## Duas versões no arquivo

O arquivo da ontologia declara duas versões, e elas mudam por motivos diferentes:

- [`language`](reference/ontology.md#language) é a versão da COGL em que o arquivo foi escrito, no formato `maior.menor`. Um leitor recusa um arquivo escrito numa versão mais nova do que a que ele conhece, em vez de ler pela metade:

    ```text
    ontology: language: version 1.1 is newer than the supported 1.0
    ```

- [`version`](reference/ontology.md#version) é a versão do conteúdo da ontologia, no formato `maior.menor.correção`. A parte do meio sobe a cada proposta da descoberta aprovada; quem muda a ontologia à mão decide o número.

A versão atual da linguagem é a **1.0**. As arestas criadas pela carga guardam a `ontology_version` em vigor quando foram criadas.

## Como uma palavra nova entra na linguagem

Uma palavra só entra junto com:

1. a gramática (`cogl/src/cogl/grammar/<tipo>.schema.yaml`), com a `description`;
2. a entrada em `cogl/src/cogl/grammar/keywords.yaml`, com a origem (`linkml` ou `cogl`), um exemplo e, se for o caso, a nota sobre a diferença em relação ao LinkML;
3. as páginas de referência geradas de novo (`.venv/bin/python -m cogl.refdocs`);
4. o código que a confere e um teste.

Os testes do pacote falham se uma palavra da gramática não tiver entrada em `keywords.yaml`, dizendo qual, ou se as páginas de referência estiverem desatualizadas. Uma palavra que muda o que um arquivo válido quer dizer sobe a versão da linguagem.

## O formato anterior

Antes da COGL 1.0, o formato era em português (`tipos`, `pai`, `relacoes`, `nome`...). Um arquivo nesse formato é recusado com a indicação do conversor, e uma palavra antiga solta num arquivo novo é acusada com a palavra nova:

```text
ontology: file is in the old Portuguese format; convert it with python3 -m ontology.migrate
type Server: pai: keyword of the old format; use 'is_a'
```

A correspondência de cada nome de dado (palavras, tipos, relações, propriedades, campos, índices e valores) está em `ontology/name_map.yaml`, e `.venv/bin/python -m ontology.migrate` converte arquivos no formato antigo. As palavras antigas que o leitor reconhece estão em `cogl/src/cogl/grammar/legacy_keywords.yaml`. Pastas, módulos e comandos mudaram assim:

| Antes | Depois |
|---|---|
| `ontologia/ontologia.yaml`, `adaptadores/`, `padroes/` | `ontology/ontology.yaml`, `adapters/`, `patterns/` |
| `ontologia/validar.py` | `ontology/validate.py`, ou `cogl validate ontology` |
| `contexto/` | `context/` |
| `descoberta/` | `discovery/` |
| `sintetico/gerar.py` | `synthetic/generate.py` |
| `propostas/pendentes/`, `aprovadas/`, `rejeitadas/`, `invalidas/` | `proposals/pending/`, `approved/`, `rejected/`, `invalid/` |
| `dados/sintetico/` | `data/synthetic/` |
| `experimentos/padroes-semanticos/` | `experiments/semantic-standards/` |
| `python3 -m contexto.carga` | `.venv/bin/python -m context.load` |
| `python3 -m sintetico.gerar` | `.venv/bin/python -m synthetic.generate` |
| `python3 -m descoberta <comando>` | `.venv/bin/python -m discovery <command>` |

Até a criação do pacote `cogl`, o leitor, o modelo, as checagens, as gramáticas e o núcleo do verificador do grafo ficavam em `ontology/` e `context/verify.py`; hoje estão em `cogl/src/cogl/`, e o projeto os importa de `cogl`.
