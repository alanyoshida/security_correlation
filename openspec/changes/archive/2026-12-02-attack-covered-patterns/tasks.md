# Tasks

## 1. Padrões

- [x] 1.1 Escrever `ontology/patterns/T1190.yaml`, `T1048.yaml`, `T1552.001.yaml`, `T1530.yaml` e `T1021.yaml`, com os saltos e os fatos do design, as perguntas, `activity` e `expected_output`. Conferir com `ontology/validate.py` e o `cogl`.
- [x] 1.2 No gerador (`synthetic/generate.py`), escrever `expected_techniques` com os valores esperados dos cinco padrões e das armadilhas, e gravá-los em `scenario.json` (`techniques`). Regenerar e recarregar os dados.
- [x] 1.3 Testes em `tests/test_scenario.py`:
  - cada padrão contra o gabarito;
  - o `api-checkout` de desenvolvimento sem ponto de entrada no horário;
  - o `bastion-pagamentos` exposto direto;
  - o `etiquetas-logistica` com o incidente anterior.
- [x] 1.4 Gravar os cinco casos em `cases/` e conferir que passam na suíte de casos.

## 2. Mapa de cobertura

- [x] 2.1 Nomear os padrões novos nas entradas do mapa, sem mudar a classificação, e gerar a página com `python -m context.attack_coverage`.
- [x] 2.2 Teste em `tests/test_attack_coverage.py`: as cinco entradas nomeiam o padrão de mesmo ID e mantêm a classificação.

## 3. Documentação e verificação

- [x] 3.1 Roteiro: um passo com a travessia do `T1530` a partir do `comprovantes-pagamentos` e o que esperar. Atualizar o R21 no roadmap.
- [x] 3.2 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, conferência do mapa, `tsc`, interface) e conferir o CI.
  - Resultado (2026-12-02): suíte do projeto 411 testes, COGL 188, interface 17, `refdocs --check`, validação da ontologia, conferência do mapa e `tsc` passando; CI verde no commit `1dc3580`.
