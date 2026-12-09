# Design

## Context

- **O fato hoje:** `context/adapt.py` monta o fato só com os campos que o adaptador declara. O `cloudtrail_data` não declara `event.outcome`, então o resultado da chamada se perde.
- **O índice:** o mapeamento de `data_access` (`context/load.py`) tem `operation`, `action` e `object`.
- **Os acessos observados (`portal/api/observed_access.py`):**
  - agregam por par numa agregação composta e contam o total e os acessos sem ator;
  - a tela (`GraphScreen.tsx`) desenha os pares como arestas pontilhadas e mostra uma legenda.
- **Os padrões T1530 e T1485** buscam os fatos `DataAccess` do alvo ou da identidade numa janela de 1 dia.

## Goals / Non-Goals

**Goals:**
- Nenhuma tentativa negada contada como acesso.
- As tentativas negadas visíveis, porque são sinal de credencial vazada ou de reconhecimento.

**Non-Goals:**
- Eventos de gerenciamento negados (IAM, STS), que entram com a segunda fatia do R27.
- Um alerta próprio para picos de tentativas negadas.

## Decisions

**1. Resultado no fato, não um índice separado.**
- `data_access.outcome` (keyword) e `data_access.error` (keyword) entram no mesmo fato `DataAccess`.
- Cada consulta decide o que contar: os acessos observados filtram, e os padrões trazem tudo, com o campo.
- *Alternativa:* descartar as negadas na carga. Foi descartada porque se perde o sinal de tentativa.
- *Alternativa:* um tipo de fato novo, como `DataAccessAttempt`. Foi descartada porque duplica a ontologia, os padrões e o mapeamento para uma diferença de um campo.

**2. Sem resultado na fonte, o fato fica sem o campo.**
- O adaptador copia `event.outcome` como está. Um documento sem ele gera um fato sem `data_access.outcome`.
- As consultas filtram por "não é `failure`", e não por "é `success`". Assim o fato sem o campo conta como acesso, que é o comportamento de hoje.
- Fatos carregados antes desta mudança continuam valendo sem recarga.
- *Alternativa:* um valor padrão na gramática do adaptador. Foi descartada porque mudaria a COGL para algo que o filtro já resolve.

**3. Acessos observados: um filtro e uma segunda agregação.**
- Os pares e o total usam `must_not: {term: {data_access.outcome: failure}}`. Assim um fato antigo sem o campo conta como acesso.
- As negadas vêm de uma segunda agregação composta, com o mesmo par, só sobre `failure`, com os `terms` de `data_access.error`. A resposta ganha `denied: {total, pairs: [...]}`.
- A permissão não se compara com tentativa negada: ser negado é o esperado sem permissão.

**4. Tela: lista, não aresta.** Uma aresta negada no grafo confundiria com acesso. A legenda ganha "N tentativas negadas", e uma lista curta mostra identidade → recurso, quantas vezes e o erro, com o corte "N de M" se passar do limite.

**5. Cenário sintético: duas negadas com IDs fixos.** São `ct-data-0114` e `ct-data-0115`, da `api-antifraude-role` no `comprovantes-pagamentos` às 03:10, com `AccessDenied`. Elas ficam depois da numeração, como a `ct-data-0113`, para os IDs de antes não mudarem. O índice `data_access` passa de 117 para 119.

## Risks / Trade-offs

- **Outras integrações podem não trazer `event.outcome`.** → Ficam como `success`, que é o comportamento de hoje. A conversão das bases públicas e o cenário sintético trazem o campo.
- **Testes que contam `data_access`.** → As contagens mudam de 117 para 119. Os testes dos acessos observados continuam com 102 acessos, porque as negadas ficam fora.
