# Tasks

## 1. Linguagem

- [x] 1.1 Acrescentar `scope` (`field`, `value`, `key`) à entidade na gramática do adaptador, com as descrições. Regenerar as páginas de referência.
- [x] 1.2 Conferir o `scope` em `cogl.checks.validate_adapter`: a normalização e a chave da lista fechada, e o tipo que aceita `LOCATED_IN`. Testes da COGL para o caso válido e para os erros.

## 2. Carga

- [x] 2.1 Fazer o `EntityIndex` saber o escopo de cada entidade (as arestas `LOCATED_IN` do arquivo do grafo e do Neo4j) e restringir os candidatos quando o documento traz o campo de escopo, com o motivo de pendência `out_of_scope`.
- [x] 2.2 Declarar o escopo da máquina em `ontology/adapters/tenable_vm.yaml`.
- [x] 2.3 Testes:
  - mesmo nome em dois projetos resolve pelo escopo;
  - candidato único fora do escopo fica pendente;
  - documento sem o campo resolve como antes;
  - a carga dos dados sintéticos continua consistente e com os mesmos alvos.

## 3. Medida e documentação

- [x] 3.1 Rodar de novo o teste de volume na escala de 10 e registrar no relatório os achados sem alvo, antes e depois.
- [x] 3.2 Atualizar a documentação da COGL (o guia de adaptadores) e o R3 no roadmap. Rodar as suítes e conferir o CI.
