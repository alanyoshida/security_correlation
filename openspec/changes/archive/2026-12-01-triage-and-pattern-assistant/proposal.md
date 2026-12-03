# Proposal

## Why

Hoje o agente do portal só roda sobre um caso salvo, que já traz o padrão escolhido. Ou seja, ele só funciona quando alguém já sabe qual é o ataque. A triagem, que é o momento em que ainda não se sabe, continua manual. O mesmo vale para escrever um padrão novo quando o ataque não tem padrão, ou nem está no ATT&CK: só quem conhece a COGL e a ontologia consegue fazer isso.

As peças já existem:

- o padrão `TRIAGEM-IP`;
- as ferramentas somente leitura (`context/toolbox.py`);
- as checagens da COGL;
- as propostas de edição (`edt-`), que já aceitam um padrão novo e o levam por teste e aprovação.

Falta um agente que use essas peças nos dois momentos.

## What Changes

- **Assistente de triagem.** Uma pessoa descreve um alerta avulso, sem caso salvo: o IP, o horário, a rede ou o escopo (opcionais) e um texto livre. O agente roda o `TRIAGEM-IP` com as mesmas ferramentas somente leitura e devolve um relatório com estrutura fixa:
  - o contexto do recurso;
  - as hipóteses de técnica, cada uma com os IDs que a sustentam e o próximo padrão a rodar;
  - as lacunas que impediram uma conclusão.

  O portal confere que todo ID citado apareceu nas respostas das ferramentas e marca os que não apareceram.
- **Assistente de padrões.** A partir de um pedido em texto, e opcionalmente de um relatório de triagem, o agente rascunha o YAML de um padrão. Ele ganha duas ferramentas novas, também somente leitura:
  - `describe_ontology`: os tipos e as relações da ontologia vigente;
  - `check_pattern`: valida o rascunho com as mesmas checagens da COGL e o ensaia sobre um alerta de exemplo, sem gravar nada. Devolve os erros, os avisos de lint e o que cada salto e cada grupo de fatos alcançou.

  O agente termina com um rascunho que passou no `check_pattern`, a justificativa e as lacunas da ontologia que encontrou.
- **O rascunho vira proposta pela mão de uma pessoa.** O portal abre o rascunho no editor da COGL. Quem tem o papel testador revisa, ajusta e salva. Isso cria uma proposta de edição `edt-` comum, pelo caminho que já existe. A proposta registra na evidência que partiu de um rascunho do agente, com o modelo e a execução. O agente nunca cria a proposta.
- **Lacunas da ontologia.** As duas execuções listam as lacunas, separadas em dois tipos:
  - falta de **dados**: um salto válido que não alcançou nada;
  - falta de **modelo**: uma relação ou um tipo que o padrão precisaria e a ontologia não tem.

  As lacunas aparecem no relatório e na evidência da proposta. Nenhuma vira proposta sozinha.
- **Laço do agente compartilhado.** O laço de `portal/api/agent.py` passa a receber o prompt de sistema, as ferramentas e a ferramenta de entrega final. Assim os três usos (teste de caso, triagem, padrão) usam o mesmo código, os mesmos limites e a mesma transcrição.

Fora do escopo:

- consultar eventos do Google SecOps: a seção `activity` dos padrões continua só em texto;
- expor as ferramentas novas no servidor MCP;
- rodar a triagem automaticamente quando chega um alerta;
- um tipo novo de proposta: o rascunho usa a espécie `edit`, que já existe;
- dados reais: as respostas das ferramentas vão para a API da Anthropic, e dados reais exigem o aval da segurança.

## Capabilities

### New Capabilities

- `triage-assistant`: o agente que investiga um alerta avulso sem padrão definido e devolve contexto, hipóteses de técnica com evidência conferida, o próximo padrão e as lacunas.
- `pattern-assistant`: o agente que rascunha um padrão de investigação, o valida e ensaia com ferramentas somente leitura, e entrega um rascunho que uma pessoa transforma em proposta de edição.

### Modified Capabilities

- `ontology-editor`: salvar uma edição pode partir de um rascunho do agente. A proposta passa a registrar essa origem na evidência, e quem salva continua sendo o autor.

## Impact

- **Código Python:**
  - `portal/api/agent.py`: o laço genérico e os endpoints novos;
  - `context/toolbox.py`: `describe_ontology` e `check_pattern`;
  - `discovery/edit.py`: evidência de origem em `create_edit`;
  - `portal/api/editor.py`: aceita a origem ao salvar.
- **Web:** uma tela nova de triagem e assistente de padrões, que reaproveita `Markdown.tsx` e o editor Monaco.
- **APIs novas:**
  - `POST /api/agent/triage` e `POST /api/agent/pattern`, ambas tarefas em segundo plano, com o papel testador;
  - o `POST /api/edits` ganha o campo opcional `drafted_by`.
- **Custo e dados:** cada execução chama a API da Anthropic (até 15 rodadas e 3 minutos). Só com dados sintéticos.
- **Testes:**
  - com o cliente falso (`tests/test_portal_agent.py`), para o laço, a conferência de IDs e o fluxo do rascunho;
  - integrados, nos dados sintéticos, para `check_pattern` e `describe_ontology`;
  - nenhum teste automático chama a API real.
