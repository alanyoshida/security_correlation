## Why

O mapa de cobertura (R20) mostra que o grafo e os fatos já respondem a várias técnicas do ATT&CK, mas só existem dois padrões de técnica (`T1071` e `T1078.004`). Para um alerta de aplicação explorada, saída de dados, segredo no código, leitura de bucket ou movimento lateral, o analista ou o agente começa por um padrão de triagem genérico e monta o resto à mão. É o item R21 do roadmap.

## What Changes

- **Cinco padrões de técnica novos** em `ontology/patterns/`, cada um com saltos, fatos, perguntas, `activity` e `expected_output`:
  - **`T1190`** (aplicação exposta explorada; início: `Compute`):
    - por onde a internet chega ao recurso: ponto de entrada (`ROUTES_TO`) ou exposição direta (`EXPOSES`);
    - o código que roda (imagem e repositório);
    - a identidade, o que ela alcança e os potes de ouro alcançados;
    - fatos: achados do recurso, da imagem e do repositório (o exploit), incidentes do recurso e achados do alcance.
  - **`T1048`** (saída de dados por outro protocolo; início: `NetworkAddress`):
    - o recurso que tinha o IP;
    - os destinos externos com que ele falou no último dia (`CONNECTS_TO` com `observed_within: P1D`);
    - o que a identidade dele alcança e os potes de ouro: o que pode ter saído;
    - fatos: os fluxos do recurso, com bytes e portas, e os achados do alcance.
  - **`T1552.001`** (credenciais em arquivos; início: `Repository`):
    - as imagens feitas do repositório e os recursos que as rodam, em quais contas;
    - a identidade desses recursos, as credenciais dela e o que alcança;
    - fatos: achados do repositório (os de segredo no código) e das imagens, e incidentes dos recursos.
  - **`T1530`** (dados de armazenamento em cloud; início: `DataStore`):
    - se o armazenamento está exposto à internet e se guarda um pote de ouro;
    - quem o alcança (`ACCESSES` ao contrário), quem pode virar essas identidades e os recursos e credenciais que agem com elas;
    - quais desses recursos estão expostos à internet;
    - fatos: achados e incidentes do armazenamento e achados de quem o alcança.
  - **`T1021`** (serviços remotos; início: `Compute`):
    - os recursos internos com que ele falou no último dia;
    - o código, a identidade e o alcance de cada um;
    - fatos: os fluxos do recurso de origem, e os achados e incidentes dos vizinhos e das imagens deles.
- **Mapa de cobertura:** as cinco entradas passam a nomear o padrão novo, e a página gerada é atualizada. A classificação não muda: `T1530` e `T1021` continuam "só contexto", porque o sinal ainda está num dado que falta.
- **Gabarito e casos:** o gerador calcula os valores esperados de cada padrão a partir do próprio plano, e cada padrão ganha um caso em `cases/`. Todos rodam sobre os dados sintéticos que já existem. O rascunho mostrou que nenhum precisa de dado novo.
- **Documentação:** um passo no roteiro e o R21 no roadmap.

Fora do escopo:
- padrões das técnicas que precisam de dados que faltam (R9, R22 a R24);
- mudanças na triagem, que continua escolhendo só os padrões `TRIAGEM-*`; os padrões novos aparecem para o agente como próximo padrão e na tela de travessia, como os atuais;
- mostrar os atributos da aresta (porta, regra, nível de acesso) na saída da ferramenta `traverse`.

## Capabilities

### New Capabilities
- `technique-patterns`: os padrões de investigação por técnica do ATT&CK, o que cada um responde a partir de qual tipo, e a regra de que cada um tem caso de teste e aparece no mapa de cobertura.

### Modified Capabilities
(nenhuma)

## Impact

- **Ontologia:** cinco arquivos novos em `ontology/patterns/`. A ontologia em si não muda.
- **Mapa:** `docs/attack-coverage/coverage.yaml` e a página gerada `docs/cobertura-attack.md`.
- **Gabarito:** `synthetic/generate.py` ganha os valores esperados dos cinco padrões, em `scenario.json`.
- **Casos:** cinco casos novos em `cases/`.
- **Testes:** `tests/test_scenario.py` (cada padrão contra o gabarito, e as armadilhas) e os testes que contam padrões ou casos.
- **Sem migração:** os padrões atuais não mudam.
