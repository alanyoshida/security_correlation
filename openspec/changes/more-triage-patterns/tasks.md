# Tasks

## 1. Padrões

- [x] 1.1 Escrever `ontology/patterns/TRIAGEM-IDENTIDADE.yaml`, `TRIAGEM-CREDENCIAL.yaml` e `TRIAGEM-IMAGEM.yaml`, com os saltos e os fatos do design, as perguntas, `activity` e `expected_output`, e os saltos `resource` e `identity` na convenção. Conferir com `ontology/validate.py`.
- [x] 1.2 No gerador (`synthetic/generate.py`), calcular os valores esperados das três triagens a partir do plano, para a `api-checkout-role` de `pagamentos-prod`, a chave `AKIASYNTEXEMPLO00001` e a imagem do `api-checkout` em `1.8.2`. Regenerar e recarregar os dados.
- [x] 1.3 Testes em `tests/test_scenario.py`:
  - cada padrão contra o gabarito;
  - a tag `1.9.0` alcança só o `api-checkout` de desenvolvimento;
  - o salto de quem usa a identidade da pessoa fica vazio.
- [x] 1.4 Gravar os três casos em `cases/` e conferir que passam na suíte de casos.

## 2. Triagem no portal

- [x] 2.1 Em `portal/api/assistants.py`:
  - o endpoint `GET /api/agent/triage/types`, para o testador, com o tipo, o padrão, os subtipos e o exemplo;
  - o prompt falando da entidade do alerta e chamando `attack_paths` com ela.
- [x] 2.2 Testes:
  - a escolha do padrão para `Credential`, `Image`, `HumanIdentity` e `WorkloadIdentity`;
  - a lista de tipos;
  - uma triagem roteirizada de uma credencial, cuja primeira travessia é o `TRIAGEM-CREDENCIAL`, com os caminhos de ataque da identidade;
  - os caminhos de ataque de uma triagem de identidade, com a prioridade 80.
- [x] 2.3 Na tela de triagem (`TriageScreen.tsx`), trocar o campo "Tipo" por uma lista com o padrão de cada tipo. Ao escolher um tipo, preencher o exemplo (observável, escopo e rede). Teste de interface: a lista traz os cinco tipos de cima, e escolher "Credential" preenche a chave do exemplo.

## 3. Documentação e verificação

- [x] 3.1 Roteiro: um passo com a triagem da chave `AKIASYNTEXEMPLO00001` e o que esperar. Atualizar o R10 no roadmap.
- [x] 3.2 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, `tsc`) e conferir o CI.
- [x] 3.3 Rodar uma triagem com o modelo real para a credencial e para a imagem, nos dados sintéticos, e registrar se o relatório cita só IDs devolvidos.
  - Resultado (2026-12-01, `python -m portal.checks.triage_types`): as duas começaram pelo próprio padrão, terminaram em 4 rodadas, com cerca de 36 s e 40 mil tokens de entrada cada, e citaram 0 IDs não comprovados.
  - A credencial teve `T1078.004` como hipótese principal; a imagem, `T1190`.
  - O agente apontou que a travessia não mostra o nível de acesso (`level`) da aresta `ACCESSES`. Isso é da saída da ferramenta `traverse`, de antes desta change.
