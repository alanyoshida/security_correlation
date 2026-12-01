# Tasks

## 1. Workflow

- [ ] 1.1 Escrever `.github/workflows/tests.yml` com os três jobs (`cogl`, `project`, `web`), disparados em push e em pull request:
  - o `project` com os serviços Neo4j e Elasticsearch e as senhas descartáveis;
  - o `.venv` na raiz do repositório;
  - a geração e a carga dos dados sintéticos;
  - a validação da ontologia;
  - a suíte.
- [ ] 1.2 Publicar e acompanhar a primeira execução. Corrigir o que só falha no CI (por exemplo uma dependência que só existe na máquina local) até os três jobs passarem.

## 2. Documentação

- [ ] 2.1 Atualizar o R6 no roadmap e citar o CI no roteiro ("Antes de começar").
