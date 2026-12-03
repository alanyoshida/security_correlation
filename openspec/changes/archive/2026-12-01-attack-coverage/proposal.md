## Why

Hoje há padrões de investigação para duas técnicas do ATT&CK (`T1071` e `T1078.004`) e não há uma visão do resto. Antes de escrever padrões em lote, é preciso saber, técnica por técnica:
- o que o grafo e os fatos que já carregamos conseguem responder;
- o que depende de dados que ainda não temos, como eventos de API, logins ou telemetria de host.

Sem essa visão, um padrão para uma técnica que depende de eventos teria saltos vazios ou inventados. Também não há como decidir quais fontes de dados valem mais a pena.

## What Changes

- **Mapa de cobertura** (`docs/attack-coverage/coverage.yaml`):
  - cobre as 101 entradas da matriz de cloud IaaS do ATT&CK v20 (57 técnicas e 44 subtécnicas), mais as técnicas de fora da matriz que já têm padrão (`T1071`);
  - cada entrada traz o ID, o nome, as táticas e a classificação:
    - **coberta:** o grafo e os fatos respondem ao contexto e ao sinal principal da técnica;
    - **só contexto:** respondem quem, onde e o que alcança, mas o sinal precisa de dados que faltam;
    - **precisa de dados:** sem os dados que faltam, o grafo quase não ajuda;
  - cada entrada traz também as relações da ontologia que a investigação usaria, os dados que faltam, os padrões que já existem, as lacunas de modelo (tipos que a ontologia não tem) e uma nota.
- **Vocabulário fechado dos dados que faltam,** no próprio arquivo. Cada tipo de dado diz o que é e a qual item do roadmap pertence. São estes: eventos de API da cloud, eventos de autenticação, telemetria de host, logs de acesso a dados, configuração e histórico de recursos, configuração do provedor de identidade, métricas.
- **Página gerada** (`docs/cobertura-attack.md`):
  - o resumo por classificação e por tática;
  - a tabela por tática;
  - quantas técnicas cada tipo de dado destravaria, para priorizar fontes novas.

  A página é gerada do YAML por `python -m context.attack_coverage`, e `--check` falha se ela estiver desatualizada, como as páginas de referência da COGL.
- **Conferência:** um teste falha se:
  - um padrão citado não existe;
  - uma relação citada não existe na ontologia;
  - um dado que falta não está no vocabulário;
  - uma técnica com padrão em `ontology/patterns/` fica fora do mapa;
  - a página está desatualizada.

  O CI roda a conferência.
- **Roadmap:**
  - um item novo para a etapa 2: padrões das técnicas cobertas, com caso de teste;
  - os dados que faltam ligados ao R9 (eventos do SecOps) ou a itens novos, conforme o vocabulário.

Fora do escopo:
- escrever padrões novos, que é a etapa 2;
- as outras matrizes do ATT&CK (Windows, Linux, containers, SaaS);
- mostrar o mapa no portal.

## Capabilities

### New Capabilities
- `attack-coverage`: o mapa de cobertura das técnicas do ATT&CK contra a ontologia e os dados carregados, a página gerada dele e a conferência que mantém os dois coerentes com os padrões e a ontologia.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- **Arquivos novos:** `docs/attack-coverage/coverage.yaml`, `docs/cobertura-attack.md` (gerada) e `context/attack_coverage.py` (leitura, conferência, geração e linha de comando).
- **Testes e CI:** `tests/test_attack_coverage.py` e um passo novo em `.github/workflows/tests.yml`.
- **Documentação:** o roadmap e uma linha no roteiro que aponta para a página.
- **Fonte:** a matriz IaaS do ATT&CK v20 (`attack.mitre.org`, licença aberta com atribuição). Os nomes das técnicas vêm de lá; a classificação e as notas são nossas.
- **Sem mudança** na ontologia, nos padrões, nos dados ou no portal.
