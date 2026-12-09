## 1. Cálculo

- [x] 1.1 `context/crown_jewel_suggestions.yaml` e a leitura com conferência
- [x] 1.2 `context/crown_jewel_suggestions.py`: candidatos sem `DESIGNATES`, os cinco sinais com evidência, ordem, corte e total

## 2. Cenário sintético

- [x] 2.1 `data_classification` no `etiquetas-logistica` e no `lake-vendas`; gabarito `crown_jewel_suggestions` calculado pelo gerador

## 3. Portal

- [x] 3.1 `GET /api/crown-jewels/suggestions` (leitor) e `suggestion` no salvar da edição, com sinais recalculados em `evidence.suggested_by` e recusa de recurso que não é candidato
- [x] 3.2 Bloco "Sugestões de potes de ouro" na tela de caminhos, com "N de M" e o botão Propor só para editores, abrindo o editor com a declaração esboçada

## 4. Testes

- [x] 4.1 Sinais e gabarito, recurso declarado fora, ordem e corte, configuração inválida
- [x] 4.2 API: leitor vê, leitor não propõe, proposta com evidência recalculada, recusa de não candidato
- [x] 4.3 Tela: bloco, "N de M" e editor pré-preenchido

## 5. Documentação

- [x] 5.1 `docs/portal.md`, roadmap e site
