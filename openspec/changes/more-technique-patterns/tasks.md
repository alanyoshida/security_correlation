# Tasks

## 1. Padrões

- [x] 1.1 Escrever `ontology/patterns/T1078.yaml`, `T1199.yaml`, `T1552.005.yaml` e `T1485.yaml`, com os saltos e os fatos do design, as perguntas, `activity` e `expected_output`. Conferir com `ontology/validate.py` e o `cogl`.
- [x] 1.2 No gerador (`synthetic/generate.py`), estender `expected_techniques` com `T1078`, `T1078_workload`, `T1199`, `T1552.005` e `T1485`. Regenerar e recarregar os dados.
- [x] 1.3 Testes em `tests/test_scenario.py`: cada padrão contra o gabarito, mais as asserções dos cenários da spec.
- [x] 1.4 Gravar os quatro casos em `cases/` e conferir que passam na suíte de casos.

## 2. Mapa de cobertura

- [x] 2.1 Nomear os padrões novos nas entradas do mapa, sem mudar a classificação, e gerar a página com `python -m context.attack_coverage`.
- [x] 2.2 Estender o teste de `tests/test_attack_coverage.py` às quatro entradas.

## 3. Documentação e verificação

- [x] 3.1 Roteiro: listar os padrões novos. Roadmap: registrar o segundo lote no R21 e anotar o achado de SSRF a plantar.
- [x] 3.2 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, conferência do mapa, `tsc`, interface).
  - Resultado (2026-12-02): suíte do projeto com 415 testes, COGL com 188 e interface com 17 (1 pulado), todas passando. Também passam o `refdocs --check`, a validação da ontologia, a conferência do mapa e o `tsc`. O CI roda depois do push.
