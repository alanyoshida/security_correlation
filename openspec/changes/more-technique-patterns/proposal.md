## Why

O primeiro lote do R21 escreveu os padrões das técnicas `T1190`, `T1048`, `T1552.001`, `T1530` e `T1021`. O mapa de cobertura aponta mais quatro técnicas que os dados sintéticos de hoje já respondem em parte, mas que ainda não têm padrão próprio:

- **contas válidas** (`T1078`), a partir da identidade;
- **relação de confiança entre contas** (`T1199`);
- **metadados da instância** (`T1552.005`);
- **destruição de dados** (`T1485`).

Para esses alertas, o analista ou o agente começa pela triagem genérica e monta à mão quem pode virar a identidade, o que ela alcança em outras contas e quais potes de ouro estão no caminho. Este é o segundo lote do R21.

## What Changes

- **Quatro padrões de técnica novos** em `ontology/patterns/`. Cada um tem saltos, fatos, perguntas, `activity` e `expected_output`.
  - **`T1078`** (contas válidas; começa numa `Identity`). Responde:
    - em qual conta está a identidade;
    - quais credenciais autenticam como ela e quais recursos agem com ela;
    - se algum desses recursos recebe tráfego da internet;
    - quem consegue se transformar nela e em quem ela se transforma;
    - o que alcança, em quais contas, e quais potes de ouro.
    - Fatos: os incidentes da identidade e das credenciais, e os achados do alcance.
    - A diferença para a `TRIAGEM-IDENTIDADE` está em quem pode virar a identidade, nos potes de ouro alcançados e na exposição de quem a usa.
  - **`T1199`** (relação de confiança; começa numa `Identity`, a que recebe a confiança). Responde:
    - em qual conta ela está;
    - quem consegue assumi-la e de quais contas;
    - quais recursos agem com quem a assume, e se estão expostos à internet;
    - o que ela alcança, em quais contas, e quais potes de ouro.
    - Fatos: os incidentes da identidade e de quem a assume, os achados do alcance e os achados dos recursos que a assumem.
  - **`T1552.005`** (metadados da instância; começa num `Compute`). Responde:
    - por onde a internet chega ao recurso;
    - qual código ele roda;
    - qual identidade a instância entrega a quem lê os metadados;
    - em quem essa identidade se transforma, o que alcança, em quais contas, e quais potes de ouro.
    - Fatos: os achados do recurso, da imagem e do repositório (onde estaria o SSRF), os incidentes da identidade e os achados do alcance.
  - **`T1485`** (destruição de dados; começa numa `Identity`). Responde:
    - quais bancos e buckets ela e as identidades em que se transforma alcançam;
    - em quais contas estão, de quem são, e quais guardam um pote de ouro;
    - quais recursos agem com ela e quais credenciais autenticam como ela.
    - Fatos: os achados e incidentes dos dados alcançados (por exemplo, versionamento desativado) e os incidentes da identidade.
- **Mapa de cobertura:** as quatro entradas passam a nomear o padrão novo, e a página gerada é atualizada. A classificação não muda: as quatro continuam "só contexto".
- **Gabarito e casos:** o gerador calcula os valores esperados de cada padrão a partir do próprio plano, e cada padrão ganha um caso em `cases/`.
- **Sem dado sintético novo.** Não há achado de SSRF no cenário. Plantar um no `api-checkout` mudaria os casos já gravados de `T1190` e `T1552.001` e o gabarito dos caminhos de ataque. O padrão `T1552.005` roda com os achados que existem, e plantar o SSRF fica anotado no roadmap.
- **Documentação:** o roteiro lista os padrões novos, e o R21 no roadmap registra o segundo lote.

Fora do escopo:
- filtrar o alcance pelo nível de acesso (escrita ou admin) na travessia: a `T1485` mostra todo o alcance a dados. O nível de cada acesso está no grafo, mas não aparece na saída da ferramenta `traverse`, o que já ficou fora do primeiro lote;
- padrões que dependem de dados que faltam: eventos de API, logs de acesso a dados e configuração do serviço de metadados (R9, R22 e R23);
- mudanças na triagem.

## Capabilities

### New Capabilities
(nenhuma)

### Modified Capabilities
- `technique-patterns`: ganha os requisitos dos padrões `T1078`, `T1199`, `T1552.005` e `T1485`. O requisito de caso de teste e mapa passa a cobrir os nove padrões de técnica.

## Impact

- **Ontologia:** quatro arquivos novos em `ontology/patterns/`. A ontologia em si não muda.
- **Mapa:** `docs/attack-coverage/coverage.yaml` e a página gerada `docs/cobertura-attack.md`.
- **Gabarito:** `synthetic/generate.py` ganha os valores esperados dos quatro padrões, gravados em `scenario.json`. Os dados precisam ser regenerados e recarregados, mas não mudam.
- **Casos:** quatro casos novos em `cases/`.
- **Testes:** `tests/test_scenario.py` e `tests/test_attack_coverage.py`.
- **Sem migração.**
