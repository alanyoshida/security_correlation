# Tasks

## 1. Mapa

- [x] 1.1 Escrever `docs/attack-coverage/coverage.yaml`:
  - a fonte (matriz IaaS, v20, URL, data e 101 entradas);
  - o vocabulário dos dados que faltam, com o item do roadmap;
  - as 101 entradas, classificadas com as relações, os dados que faltam, os padrões, as lacunas de modelo e a nota;
  - o `T1071`, de fora da matriz.

## 2. Conferência e página

- [x] 2.1 `context/attack_coverage.py`: a leitura, a conferência do design, a geração de `docs/cobertura-attack.md` e a linha de comando (`--check`).
- [x] 2.2 Testes em `tests/test_attack_coverage.py`:
  - o mapa em vigor passa;
  - cada erro da conferência é apontado (dado fora do vocabulário, relação inexistente, padrão de técnica sem entrada, `covered` com dado faltando, página desatualizada);
  - o `T1190` aparece como coberto e o `T1110.003` como `needs_data`.
- [x] 2.3 Gerar a página e acrescentar `python -m context.attack_coverage --check` ao CI.

## 3. Roadmap e verificação

- [x] 3.1 Roadmap:
  - o R20 (este mapa) e o R21 (padrões das técnicas cobertas);
  - os itens novos de dados: R22 (logs de acesso a dados), R23 (configuração de recursos e do provedor de identidade) e R24 (métricas);
  - a ligação dos eventos ao R9.

  Uma linha no roteiro apontando para a página.
- [ ] 3.2 Rodar as suítes (projeto, COGL, `refdocs --check`, validação da ontologia, `tsc`) e conferir o CI.
