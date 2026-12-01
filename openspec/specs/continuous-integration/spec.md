# continuous-integration Specification

## Purpose
Garante que toda mudança enviada ao GitHub passa pelas mesmas verificações que hoje rodam à mão: os testes da COGL e do projeto, a referência da COGL, a ontologia e os tipos da interface.

## Requirements

### Requirement: Verificação a cada push e pull request
Todo push e todo pull request SHALL disparar a verificação, com três partes independentes:
- a COGL (testes e referência);
- o projeto (ontologia e suíte, sobre os dados sintéticos carregados);
- a interface (checagem de tipos com o TypeScript do projeto).

Uma falha em qualquer parte MUST deixar a verificação vermelha, dizendo qual parte falhou.

#### Scenario: Push com um teste quebrado
- **WHEN** um push traz uma mudança que quebra um teste do projeto
- **THEN** a parte do projeto falha, mostrando o teste, e as outras partes mostram o próprio resultado

### Requirement: Bancos e dados do CI
A parte do projeto SHALL rodar com o Neo4j e o Elasticsearch nas versões do `docker-compose.yml`, com os dados sintéticos gerados e carregados no próprio job. As senhas dos bancos MUST ser descartáveis, valendo só durante o job, e nenhum segredo do `.env` MUST ir para o repositório.

#### Scenario: Suíte com os bancos
- **WHEN** a parte do projeto roda
- **THEN** os testes que dependem dos bancos rodam, em vez de serem pulados por falta de dados

### Requirement: O que fica fora do CI
Os testes que precisam do Keycloak, do navegador ou da API da Anthropic MUST se pular sozinhos no CI, dizendo o motivo, sem falhar a verificação.

#### Scenario: Sem Keycloak
- **WHEN** a suíte roda no CI, onde o Keycloak não existe
- **THEN** os testes de interface e do Keycloak aparecem como pulados, e a verificação passa
