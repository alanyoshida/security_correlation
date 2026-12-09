## 1. Regra dos logs de eventos

- [x] 1.1 Levar `is_event_log(adapter)` para `cogl/src/cogl/checks.py` e fazer `discovery/relationships.py` importar de lá
- [x] 1.2 Em `validate_adapter`, recusar `relationships` não vazio quando o fato declara `actor`, com mensagem em inglês que diz que o par ator e alvo fica no fato
- [x] 1.3 Testes na COGL: log com relação recusado; achados com relação aceito; inventário aceito
- [x] 1.4 Referência da COGL atualizada (`python -m cogl.refdocs`) e `--check` passando
- [x] 1.5 Conferir que o `ontology/validate.py` passa e que a proposta pendente `reg-b1b6748731` continua válida

## 2. Conferência da divisão entre os bancos

- [x] 2.1 `context/storage_check.py`: contagens por tipo, por relação e por índice de fatos, somente leitura
- [x] 2.2 Avisos de média por origem (`--max-average`, padrão 20) e de fração de `ExternalEndpoint` (`--max-external`, padrão 0,25), com saída de texto e `--json`, e código de saída 1 quando há aviso
- [x] 2.3 Testes de unidade com grafos montados: sintético sem aviso, relação com 200 arestas por origem, destinos externos demais
- [x] 2.4 Teste de integração sobre a carga sintética: nenhum aviso e nada gravado

## 3. Carga e CI

- [x] 3.1 `context/load.py`: `summary["storage"]` com o resultado da conferência, sem mudar `consistent`
- [x] 3.2 Passo "Storage split" em `.github/workflows/tests.yml`, depois da carga

## 4. Medida dos fluxos em escala

- [x] 4.1 `experiments/volume/scale.py`: opção `--flow-destinations N`, sem sorteio (N fluxos a mais por cópia, das mesmas origens, cada um para um destino externo diferente)
- [x] 4.2 Rodar com N = 10, 1.000 e 10.000 numa escala pequena e registrar os números e a leitura deles em `experiments/volume/RELATORIO.md`
- [x] 4.3 Restaurar a carga normal de `data/synthetic` ao fim

## 5. Documentação

- [x] 5.1 Explicar a divisão e a conferência na página da carga ou da ontologia em `docs/`, e sincronizar o site
- [x] 5.2 R25 como "em andamento" no roadmap, com o link para a change
