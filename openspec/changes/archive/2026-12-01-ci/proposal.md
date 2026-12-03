# Proposal

## Why

O projeto tem mais de 330 testes Python, 184 da COGL, a checagem da referência da COGL e a de tipos da interface. Hoje todos rodam só à mão. Nesta semana, dois tropeços passaram por esse buraco:
- testes que fixavam o tamanho do grafo quebraram quando os dados sintéticos cresceram;
- um `npx tsc` usou o TypeScript do sistema em vez do 7.0 do projeto.

Rodar tudo a cada push pega isso antes de chegar a um branch compartilhado. É o item R6 do roadmap.

## What Changes

- **Um workflow do GitHub Actions** (`.github/workflows/tests.yml`), disparado em push e em pull request, com três jobs:
  - **`cogl`:** instala o pacote da COGL e roda os testes dele e `refdocs --check`;
  - **`project`:** sobe o Neo4j e o Elasticsearch nas mesmas versões do `docker-compose.yml`, como serviços do job. Depois cria o `.venv` (o teste do servidor MCP chama `.venv/bin/python`), gera os dados sintéticos, carrega os bancos, valida a ontologia e roda a suíte do projeto;
  - **`web`:** instala as dependências da interface com `npm ci` e roda `npm run typecheck`, que usa o TypeScript do projeto.
- **Senhas descartáveis** para os bancos do CI, que só existem durante o job. Nenhum segredo do `.env` vai para o repositório nem para o GitHub.
- **Testes fora do CI:**
  - os da interface (Playwright e Keycloak) e o do Keycloak, que já se pulam sozinhos sem os serviços;
  - os que chamam a API da Anthropic, porque nenhum teste automático chama.

Fora do escopo: rodar os testes de interface no CI (precisaria do Keycloak, dos usuários e do navegador), implantar algo e exigir a aprovação do CI para fazer merge, que é uma configuração do repositório.

## Capabilities

### New Capabilities

- `continuous-integration`: o que roda a cada push e pull request, com quais serviços e dados, e o que fica de fora.

### Modified Capabilities

Nenhuma.

## Impact

- **Arquivo novo:** `.github/workflows/tests.yml`.
- **Python:** as dependências vêm de `requirements.txt` e `portal/requirements.txt`, já no repositório.
- **Tempo:** cada push roda os três jobs em paralelo, e o `project` leva alguns minutos (subir os bancos, carregar, cerca de 200 s de testes).
- **Custo:** os minutos do GitHub Actions do repositório.
