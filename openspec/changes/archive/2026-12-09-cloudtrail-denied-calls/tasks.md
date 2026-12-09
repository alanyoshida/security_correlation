## 1. Fato e carga

- [x] 1.1 `cloudtrail_data` e `db_audit`: `data_access.outcome` (padrão `success`) e `data_access.error`; mapeamento em `context/load.py`; descrição do `DataAccess` e da busca de fatos (`context/toolbox.py`)

## 2. Cenário sintético

- [x] 2.1 Duas leituras negadas da `api-antifraude-role` (`ct-data-0114`, `ct-data-0115`), o resultado no gabarito, os dados regenerados e as contagens dos testes

## 3. Acessos observados

- [x] 3.1 `portal/api/observed_access.py`: pares e total só com `success`, e `denied` à parte por par, com erros
- [x] 3.2 `GraphScreen.tsx`: "N tentativas negadas" na legenda e a lista dos pares, com "N de M"
- [x] 3.3 Testes da API e da tela

## 4. Bases públicas e documentação

- [x] 4.1 `experiments/public-datasets`: tirar a fonte `cloudtrail_denied` e as negadas pelo adaptador; relatório atualizado
- [x] 4.2 `docs/portal.md`, roadmap e site
