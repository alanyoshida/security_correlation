# Conferir e comparar um grafo

A validação (`cogl validate`) confere os arquivos. Este guia confere os **dados**: se os nós e as arestas carregados no grafo cumprem a ontologia, e o que mudaria nessa conferência com uma versão nova da ontologia, antes de aprová-la.

Os comandos rodam na raiz do repositório, com os dados sintéticos do projeto carregados no Neo4j:

```console
$ .venv/bin/python -m synthetic.generate
$ .venv/bin/python -m context.load
```

Os resultados mostrados abaixo são os desses dados. Os arquivos de trabalho ficam em `data/`, que está fora do git.

## Exportar o grafo

`cogl verify` lê o grafo de um arquivo JSON, no formato `{"nodes": [{"id", "type", "props"}], "edges": [{"from", "relationship", "to", "props"}]}`. O projeto exporta o Neo4j para esse formato, só com leitura:

<!-- run -->
```console
$ .venv/bin/python -m context.export_graph --out data/graph.json
138 nodes and 253 edges written to data/graph.json
```

O mesmo arquivo pode vir de qualquer outro lugar: o verificador não sabe de onde os nós e as arestas saíram.

## Conferir com `cogl verify`

<!-- run -->
```console
$ .venv/bin/cogl verify --ontology ontology --graph data/graph.json
no defects
```

O comando sai com zero quando não há defeito e com 1 quando há; um arquivo fora do formato é recusado com código 2 e a explicação (`missing list(s): edges`, por exemplo). Com `--json`, o resultado é um objeto com o resumo por classe e a lista de defeitos:

<!-- run -->
```console
$ .venv/bin/cogl verify --ontology ontology --graph data/graph.json --json
{
 "summary": {},
 "defects": []
}
```

## Ler o relatório

Quando há defeitos, o relatório começa pelo total e pela contagem de cada classe, e depois lista cada defeito numa linha, com a classe, o elemento (`node <id>` ou `edge <origem> -<RELAÇÃO>-> <destino>`) e o motivo. A seção [Comparar duas versões da ontologia](#comparar-versoes) mostra um relatório de verdade. As classes mantêm os códigos D01 a D18 do experimento em `experiments/semantic-standards/PROTOCOLO.md`, para que a cobertura possa ser comparada:

| Classe | O que é | De onde vem | O que fazer |
|---|---|---|---|
| D01 | nó de um tipo que a ontologia não declara | sempre conferido | declarar o tipo, ou corrigir o tipo gravado pela fonte |
| D02 | nó de um tipo abstrato ou de um mixin | `abstract`, `mixin` | gravar o nó com um tipo concreto descendente |
| D03 | aresta saindo de um tipo que a relação não aceita | `from` da relação | aceitar o tipo em `from`, ou corrigir a regra do adaptador |
| D04 | aresta chegando a um tipo que a relação não aceita | `to` da relação | aceitar o tipo em `to`, ou corrigir a regra do adaptador |
| D05 | aresta de uma relação que a ontologia não declara | sempre conferido | declarar a relação, ou corrigir o nome |
| D06 | aresta sem `source` | `required` em `edge_properties` | gravar o sistema de origem |
| D07 | aresta sem `since` | `required` em `edge_properties` | gravar o início da validade |
| D08 | aresta que termina antes de começar (`until` anterior a `since`) | sempre conferido | corrigir as datas |
| D09 | valor do tipo errado (uma data que não é data, um texto onde se espera número) | `range` | corrigir o valor ou o `range` |
| D10 | aresta para ou de um nó que não existe | sempre conferido | carregar o nó, ou remover a aresta órfã |
| D11 | nó ou aresta sem uma propriedade obrigatória | `required` | preencher a propriedade |
| D12 | nós que repetem uma chave única | `unique_keys` | juntar os nós duplicados |
| D13 | regra condicional não cumprida | `rules` | cumprir a regra; a mensagem é a `description` dela |
| D14 | número fora do mínimo ou do máximo declarado | `minimum_value`, `maximum_value` | corrigir o valor |
| D15 | relação de fatos gravada como aresta do grafo | `storage: facts` na relação | guardar o ID do alvo no documento do fato |
| D16 | valor fora da lista declarada | `range` com o nome de uma lista | corrigir o valor, ou acrescentá-lo à lista |
| D17 | nó sem uma relação que ele precisa ter | `required_from` | criar a aresta, ou resolver a pendência na fonte |
| D18 | alvo ligado a duas origens ao mesmo tempo | `single_source` | fechar o período (`until`) da origem antiga |

"Sempre conferido" quer dizer que vale mesmo sem nenhuma declaração. As outras classes só aparecem quando a ontologia declara a palavra da coluna "De onde vem", e por isso mudam quando a ontologia muda.

## Comparar duas versões da ontologia { #comparar-versoes }

Uma regra ou restrição nova pode acusar defeitos em dados que já estavam no grafo. `cogl compare` confere o mesmo grafo com duas versões da ontologia e mostra o que só uma delas acusa, para que o efeito seja visto antes da aprovação.

Faça uma cópia da pasta da ontologia:

<!-- run -->
```console
$ cp -r ontology data/ontology-next
```

e, em `data/ontology-next/ontology.yaml`, exija que todo recurso tenha unidade de negócio e que um responsável achado só no nível da organização diga o quanto se confia nele. Acrescente às relações `BELONGS_TO` e `OWNED_BY` que já existem:

<!-- check: ontology -->
```yaml
relationships:
  - name: BELONGS_TO
    required_from: [Resource]
  - name: OWNED_BY
    rules:
      - description: An owner found only at the organization level must say how confident it is.
        preconditions: {slot_conditions: {origin_level: {equals_string: organization}}}
        postconditions: {slot_conditions: {confidence: {required: true}}}
```

Primeiro, a versão nova sozinha:

<!-- run -->
```console
$ .venv/bin/cogl verify --ontology data/ontology-next --graph data/graph.json
3 defect(s)
  D13 conditional rule not met: 2
  D17 node without a relationship it must have: 1

D13 edge arn:aws:ec2:sa-east-1:222222222205:instance/i-236e9889600200689 -OWNED_BY-> seguranca@exemplo.test: rule not met: An owner found only at the organization level must say how confident it is.
D13 edge arn:aws:s3:::backup-2019 -OWNED_BY-> seguranca@exemplo.test: rule not met: An owner found only at the organization level must say how confident it is.
D17 node //compute.googleapis.com/projects/synt-orfao/zones/southamerica-east1-a/instances/vm-esquecida: no current BELONGS_TO edge
```

Depois, a comparação, com a versão atual primeiro e a nova depois:

<!-- run -->
```console
$ .venv/bin/cogl compare --ontology ontology --ontology data/ontology-next --graph data/graph.json
0 defect(s) found by both versions
only with ontology: 0
only with data/ontology-next: 3
  D13 conditional rule not met: 2
    edge arn:aws:ec2:sa-east-1:222222222205:instance/i-236e9889600200689 -OWNED_BY-> seguranca@exemplo.test: rule not met: An owner found only at the organization level must say how confident it is.
    edge arn:aws:s3:::backup-2019 -OWNED_BY-> seguranca@exemplo.test: rule not met: An owner found only at the organization level must say how confident it is.
  D17 node without a relationship it must have: 1
    node //compute.googleapis.com/projects/synt-orfao/zones/southamerica-east1-a/instances/vm-esquecida: no current BELONGS_TO edge
```

O relatório diz quantos defeitos as duas versões acusam juntas e, para cada versão, os que só ela acusa, por classe. Aqui, a versão atual não acusa nada que a nova não acuse, e a nova traz três defeitos: a máquina `vm-esquecida`, de um projeto sem unidade de negócio, e as duas arestas `OWNED_BY` que vieram do nível da organização sem `confidence`. Com isso na mão, a decisão é sobre os dados (resolver a pendência, gravar a confiança) ou sobre a regra (aprová-la assim, ou mudar a regra).

O comando sai com zero quando não há diferença e com 1 quando há; `--json` devolve `only_a`, `only_b` e `both`. Uma mudança que só mexe em descrições não muda nada:

<!-- run -->
```console
$ .venv/bin/cogl compare --ontology ontology --ontology ontology --graph data/graph.json
no difference in defects (0 found by both)
```

## A conferência na carga

A carga do projeto roda o mesmo verificador no fim, sobre o que acabou de gravar no Neo4j, e põe a contagem por classe no resumo, em `defects`. Um defeito não desfaz a carga. Trecho do resumo impresso por `.venv/bin/python -m context.load` com os dados sintéticos:

```json
 "neo4j": {
  "nodes": 138,
  "edges": 253
 },
 "defects": {},
 "consistent": true
```

`consistent` diz se o Neo4j e o Elasticsearch ficaram com as contagens esperadas; o comando sai com 1 quando não ficaram. Para conferir o grafo carregado sem exportar, direto do Neo4j:

<!-- run -->
```console
$ .venv/bin/python -m context.verify
no defects
```

`context.load` e `context.verify` aceitam `--ontology <pasta>` para usar outra versão da ontologia, e `context.verify` aceita `--json`, como `cogl verify`.
