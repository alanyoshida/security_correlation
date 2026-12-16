# Proposta: exposição a partir de fontes, por adaptadores (R7)

## Why

Os caminhos de ataque (R1) partem da exposição à internet: as arestas `EXPOSES` e `ROUTES_TO` e os nós `Internet` e `EntryPoint`. Hoje essa exposição só existe porque o gerador sintético a escreve direto no grafo (`add_exposure` em `synthetic/generate.py`). Nenhuma fonte a traz. Com dados de verdade, o grafo não teria exposição, e nenhum caminho de ataque apareceria.

Um adaptador da COGL não consegue declarar essa exposição. Faltam três coisas:

- ele só liga entidades que já existem no grafo, e a porta de entrada (o load balancer, o Ingress) só existe na fonte;
- o nó `internet` não está em nenhum campo do documento;
- uma regra não tem fim de validade nem propriedades na aresta (porta, protocolo e a regra que abre a exposição).

## What Changes

A change tem duas fases, nesta ordem.

**Fase 1: a linguagem e os adaptadores sobre dados sintéticos.**

- **Na COGL, quatro palavras novas, todas opcionais.** Um adaptador sem elas funciona como hoje.
  - **`fixed` numa entidade:** a entidade é sempre o mesmo nó, de um tipo com chave fixa (hoje só `Internet`), e não vem de um campo do documento. A carga cria o nó se ele não existir.
  - **`create` numa entidade:** a entidade é criada a partir do documento, com o ID e os atributos lidos de campos brutos. É o caso da porta de entrada, que só a fonte conhece. A entidade usa uma das quatro formas: `normalization`, `address`, `fixed` ou `create`.
  - **`until` numa regra:** o campo bruto com o fim da validade da aresta.
  - **`attributes` numa regra:** as propriedades da aresta lidas de campos brutos, conferidas contra os atributos da relação na ontologia.
- **Três fontes de exposição, cada uma com o seu adaptador e o formato da fonte:**
  - `cloud_exposure`: os load balancers e os IPs públicos com as regras de security group abertas para `0.0.0.0/0`, no formato que sairia do Cartography;
  - `cspm_exposure`: os buckets e bancos com acesso público, como o CSPM aponta;
  - `kubernetes_exposure`: os `Ingress` e os `Service` do tipo `LoadBalancer`, com o workload para onde mandam o tráfego.
- **No gerador:** a exposição do cenário passa a sair como documentos dessas três fontes. **BREAKING (interno):** `add_exposure` deixa de escrever no grafo, e a carga é quem cria as arestas. O cenário fica igual: o load balancer do `api-checkout`, o IP público do bastion, o bucket público e o load balancer de desenvolvimento, encerrado antes do alerta. Os caminhos de ataque e as prioridades não mudam.

**Fase 2: o ensaio com o Cartography.**

- O ensaio da AWS simulada (`experiments/aws-rehearsal`) ganha um load balancer, um security group aberto, uma instância com IP público e um bucket público. O cluster kind ganha um `Ingress` e um `Service` do tipo `LoadBalancer`.
- Um exportador lê o grafo que o Cartography gravou e escreve os documentos de `cloud_exposure` e `kubernetes_exposure`. Os mesmos adaptadores da fase 1 os carregam, sem código por fonte.
- O relatório do ensaio registra o que o Cartography traz e o que falta, com os rótulos conferidos no grafo dele. Dados reais continuam dependendo do aval da segurança.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `source-adapters`: entidade fixa, entidade criada a partir do documento, fim da validade e atributos na regra.
- `internet-exposure`: a exposição passa a vir de adaptadores das três fontes, nos dados sintéticos e no ensaio com o Cartography.

## Impact

- **COGL:**
  - `cogl/src/cogl/grammar/adapter.schema.yaml`, `cogl/src/cogl/checks.py` e `keywords.yaml`;
  - as páginas de referência, regeneradas;
  - o guia de adaptadores e os testes da COGL.
- **Carga:** `context/adapt.py` (resolução das entidades fixas e criadas, `until` e propriedades) e `context/load.py` (gravação dos nós criados, que saem com a fonte).
- **Ontologia:** três adaptadores novos em `ontology/adapters/`. Nenhum tipo ou relação muda.
- **Gerador:** `synthetic/generate.py`, com os documentos brutos das três fontes no lugar da escrita direta da exposição.
- **Testes:** os de adaptadores, exposição e caminhos de ataque passam a carregar a exposição pelos adaptadores, com o mesmo gabarito.
- **Ensaio:** `experiments/aws-rehearsal` (seed, manifestos do kind, exportador e relatório) e `ontology/cartography-mapping.md`.
- **Documentação:** `docs/roteiro-investigacao.md` e o roadmap.
