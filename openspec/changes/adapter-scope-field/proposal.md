# Proposal

## Why

O adaptador `tenable_vm` liga um achado à máquina pelo nome da VM, sem conta nem projeto. Na AWS, o ID da instância é único. No GCP, o nome da VM só é único dentro do projeto. Com o mesmo nome em mais de um projeto, o adaptador faz o certo e recusa adivinhar, mas o achado fica sem alvo. No teste de volume, isso deixou 7,1% dos achados sem alvo, e todos eram de VMs do GCP.

O documento traz a conta ou o projeto (`cloud.account.id`), mas a COGL não tem como dizer "desambigue pelo escopo deste campo". É o item R3 do roadmap, e é uma mudança da linguagem.

## What Changes

- **A COGL ganha `scope` numa entidade do adaptador:**

  ```yaml
  entities:
    machine:
      field: asset.cloud.instance_id
      type: VirtualMachine
      normalization: {value: identity, key: last_segment}
      scope: {field: cloud.account.id, value: identity, key: last_segment}
  ```

  Quando o documento traz o campo de escopo, os candidatos da entidade ficam restritos aos que estão (`LOCATED_IN`) num escopo cuja chave casa com o valor. Um candidato único também passa por essa restrição: se ele estiver noutro escopo, o achado fica pendente como "fora do escopo", em vez de ganhar um alvo errado. Sem o campo no documento, nada muda.
- **O validador da COGL confere o `scope`:** a normalização e a chave vêm da lista fechada, e o tipo da entidade precisa aceitar `LOCATED_IN`.
- **A referência e a documentação da linguagem** ganham o campo.
- **A carga:** o índice de entidades passa a saber o escopo de cada entidade, pelas arestas `LOCATED_IN` do inventário, e o motivo novo de pendência é `out_of_scope`.
- **O adaptador `tenable_vm`** declara o escopo da máquina.
- **O teste de volume** roda de novo na escala de 10 e registra a queda dos achados sem alvo.

Fora do escopo: o escopo por mais de um nível (organização ou pasta) e a resolução por endereço e instante, que é o R18.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `source-adapters`: um adaptador pode declarar o escopo de uma entidade para desambiguar o alvo.

## Impact

- **COGL:**
  - a gramática do adaptador (`cogl/src/cogl/grammar/adapter.schema.yaml`);
  - `checks.validate_adapter`;
  - as páginas de referência, regeneradas;
  - a documentação da linguagem;
  - os testes da COGL.
- **Projeto:** `context/adapt.py` (o índice de entidades e a resolução), `ontology/adapters/tenable_vm.yaml` e os testes dos adaptadores.
- **Experimento:** `experiments/volume`, com a nova medida.
- **Compatibilidade:** o campo é opcional. Os adaptadores sem ele resolvem como antes.
