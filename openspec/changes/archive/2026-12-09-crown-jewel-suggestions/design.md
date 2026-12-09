# Design

## Context

- **Potes de ouro:** os potes vêm do `crown_jewels.yaml`, e a carga cria os nós `CrownJewel` e as arestas `DESIGNATES` (`context/crown_jewels.py`). O arquivo muda só por proposta de edição (`discovery/edit.py`, `create_edit`), com teste, casos e aprovação no portal.
- **Precedente de evidência:** o editor já recebe `drafted_by` do assistente de padrões e o guarda na evidência, lido do resultado guardado no servidor, e não do corpo da requisição.
- **Sinais disponíveis:**
  - a unidade de negócio vem das arestas `BELONGS_TO` da cascata;
  - os riscos são fatos `Risk` (`REFERS_TO` da unidade, do serviço ou do recurso);
  - as permissões são arestas `ACCESSES` com `level`;
  - os acessos observados e as negadas estão no índice `data_access`.
- **Cenário sintético:** os recursos de dados não têm classificação. Os riscos altos são da Pagamentos e da Logística.

## Goals / Non-Goals

**Goals:**
- Candidatos com evidência, calculados de forma determinística, nos dados sintéticos e no que vier das fontes.
- O caminho até a proposta passando pela revisão que já existe.

**Non-Goals:**
- Pontuação com pesos. Os sinais são contados, e a evidência mostra cada um. Pesos ficam para quando houver dados reais para calibrar.
- Sugerir recursos que não são de dados, como uma role com acesso a tudo. Isso seria outro sinal, para depois.
- Modelo de linguagem. O cálculo não usa um, nem nos dados sintéticos.
- Propostas criadas automaticamente. A declaração precisa de motivo, dono e impacto, que só uma pessoa sabe. Propostas automáticas encheriam a fila de revisão de rascunhos incompletos.

## Decisions

**1. Módulo `context/crown_jewel_suggestions.py`, com `suggest(graph, facts, at, limit)`.**
- Uma consulta Cypher traz os `Database` e `Bucket` sem `DESIGNATES` em vigor, com nome, unidade (`BELONGS_TO`), classificação e o número de identidades com `ACCESSES` de nível `write`.
- Os riscos vêm do índice `risks`, abertos e com alvo na unidade, no serviço ou no recurso.
- O uso observado é uma agregação no `data_access` por alvo, com identidades distintas e negadas na janela.
- O resultado é `{"total", "shown", "candidates": [{"id", "name", "type", "scope", "signals": [{"kind", "evidence"}]}]}`.

**2. Configuração em `context/crown_jewel_suggestions.yaml`,** como o `attack_paths.yaml`:
- classes de dados;
- gravidades de risco;
- mínimo de identidades com escrita (2);
- janela do uso observado (P30D) e mínimo de identidades (3);
- palavras do nome.

O arquivo é conferido na leitura, e um erro dá mensagem clara.

**3. Nome por palavra, sem acento e sem diferença de maiúsculas.**
- As palavras padrão são `pagamento`, `cartao`, `card`, `cliente`, `customer`, `pii`, `folha`, `payroll`, `backup` e `secret`.
- *Alternativa descartada:* expressões regulares, que são mais difíceis de revisar.

**4. API e tela.**
- `GET /api/crown-jewels/suggestions?limit=` responde a quem tem papel de leitor.
- O bloco fica na tela de caminhos de ataque, que é onde os potes importam. Ele mostra "N de M", e o botão **Propor** aparece só para editores.
- O botão abre o editor no `crown_jewels.yaml`, com uma declaração esboçada no fim do arquivo:
  - `id` e `name` vêm do recurso;
  - `designates` vem pelo ID;
  - `reason`, `owner` e `impact` ficam para a pessoa preencher.
- O editor manda `suggestion: <id do recurso>` ao salvar.

**5. Evidência recalculada no servidor.**
- O endpoint de salvar edição recebe `suggestion`, chama `suggest` só para aquele recurso e passa os sinais a `create_edit(..., suggested_by=...)`.
- Se o recurso não for mais candidato, por já estar designado ou sem sinais, a edição é recusada com o motivo.
- *Por que no servidor:* a evidência não pode vir da tela, pelo mesmo motivo do `drafted_by`.

**6. Gabarito.**
- O gerador grava em `scenario.json` (`crown_jewel_suggestions`) os candidatos e os tipos de sinal, calculados pelo próprio plano: classes, riscos por unidade, permissões, acessos e nomes.
- O resultado esperado no cenário:
  - `etiquetas-logistica`: classificação e risco;
  - `db-rotas`: risco e escrita;
  - `db-pagamentos-dev`: risco e nome;
  - `lake-vendas`: classificação;
  - `backup-2019`: nome.

## Risks / Trade-offs

- **Muitos candidatos com dados reais.** → O corte com total, e a ordem por número de sinais. Os limites ficam na configuração.
- **Classificação inexistente nas fontes reais.** → O sinal só aparece quando o inventário traz a propriedade. A ausência dele não esconde os outros sinais.
- **Dono da proposta.** O autor é a pessoa que salva, como em toda edição. A sugestão é evidência, não autoria.
