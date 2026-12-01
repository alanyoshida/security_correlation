# Tasks

## 1. Especialistas reutilizáveis

- [x] 1.1 Extrair `triage_work` e `pattern_work` de `portal/api/assistants.py` (D1), com o `Toolbox`, o cliente, o modelo e os limites como parâmetros. Os endpoints chamam essas funções. Os testes atuais da triagem e do assistente de padrões devem continuar passando.
- [x] 1.2 Criar o especialista em consultas (D3): o prompt, as ferramentas, a entrega estrita `query_result` e a função `query_work`.

## 2. Delegação no agente de investigação

- [x] 2.1 Criar as ferramentas `delegate_triage`, `delegate_pattern` e `delegate_query` (D2), executadas em `investigate.py`, com:
  - o `seen` compartilhado e as delegações em `UNSEEN` (D4);
  - o orçamento (D5);
  - o registro em `delegations` na mensagem;
  - o uso somado.
- [x] 2.2 Acrescentar ao prompt do agente quando delegar e o que esperar de cada especialista.
- [x] 2.3 Testes com `FakeClient` sobre as ferramentas reais:
  - a triagem delegada devolve o relatório conferido, e um ID que o especialista achou pela ferramenta é comprovado na resposta do agente;
  - um ID só do texto do especialista não é comprovado;
  - o padrão delegado fica guardado como `pattern_draft`, com `ready_for_editor`;
  - a consulta delegada traz as consultas e os totais;
  - uma delegação no limite de rodadas volta como incompleta;
  - o uso dos especialistas soma ao da mensagem;
  - os especialistas não têm ferramentas de delegação.

## 3. Tela

- [x] 3.1 Criar a seção "Delegações" na resposta (D7), com o botão "Abrir no editor" para um rascunho sem erros. Rodar `tsc` e criar um teste de tela com resposta roteirizada.

## 4. Documentação e verificação

- [x] 4.1 Atualizar o roteiro (passo "Investigar com o agente") e o R16 no roadmap.
- [ ] 4.2 Rodar as suítes e conferir o CI.
- [x] 4.3 Verificação manual com a chave da API:
  - uma pergunta que leva à triagem delegada;
  - um pedido de padrão;
  - uma consulta por unidade de negócio.
