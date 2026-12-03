## Why

Hoje os caminhos de ataque (R1) só seguem a identidade do recurso exposto. Um atacante que domina o recurso exposto também pode pular para outro recurso com que ele já conversa na rede, e daí seguir a identidade desse segundo recurso. Os fluxos de rede do R8 já trazem essas conversas como arestas `CONNECTS_TO`. Falta o salto no padrão e na nota. É o item R17 do roadmap.

Nos dados sintéticos, o `api-checkout` exposto falou com o `api-antifraude` na porta 8080 às 03:10, dois minutos antes do alerta. A role do `api-antifraude` lê o `db-pagamentos`, que é um pote de ouro. Hoje esse caminho não aparece.

## What Changes

- **Salto lateral no padrão `CAMINHO-ATAQUE`:** um salto opcional `lateral`, do recurso exposto (`exposed_compute` ou `routed`) para outro `Compute` interno por `CONNECTS_TO`, com um único nível. A partir dele seguem a imagem, o repositório, a identidade, as roles assumíveis e o alcance desse segundo recurso, como já acontece com o primeiro.
- **Janela de observação num salto (COGL):** um campo novo no salto, `observed_within` (uma duração ISO 8601, como `P30D`). Ele faz uma aresta valer se foi observada na janela que termina no instante pedido (`since <= at` e `until` depois de `at - janela`), e não só se está em vigor exatamente no instante. Uma conexão é uma observação: a do cenário terminou às 03:10:05 e não estaria "em vigor" às 03:12. O campo entra na gramática, no servidor de linguagem, nas páginas de referência e na travessia.
- **Explorabilidade e nota:** o caminho lateral é marcado com `lateral: true` e traz a aresta `CONNECTS_TO` (porta, protocolo, fluxos, primeira e última vez). A nota ganha o fator `lateral`, com os pesos em `attack_paths.yaml`:
  - `direct: 1.0`: caminhos sem salto, que mantêm as notas atuais (80, 60, 60, 11, 11);
  - `public_exploit`, `critical` e `none`: pelos achados abertos no segundo recurso, na imagem ou no código dele.

  Os achados do primeiro recurso continuam valendo para a explorabilidade, como hoje.
- **Tela e triagem:** a tela de caminhos mostra o passo lateral (porta e fluxos) e o fator novo. A triagem e o agente recebem os caminhos laterais pela mesma ferramenta `attack_paths`, sem mudança de interface.
- **Documentação:** o roteiro, a página do padrão e o R17 no roadmap.

Fora do escopo:
- mais de um salto lateral;
- alcance pelas regras de security group sem fluxo observado;
- movimento lateral por identidade (a mesma credencial em vários recursos).

## Capabilities

### New Capabilities
<!-- nenhuma -->

### Modified Capabilities
- `attack-paths`: o caminho pode ter um salto lateral por `CONNECTS_TO` observado numa janela; a nota ganha o fator `lateral`; a tela mostra o salto.

## Impact

- **Padrão e pesos:** `ontology/patterns/CAMINHO-ATAQUE.yaml` (novo salto, com `observed_within`) e `context/attack_paths.yaml` (fator `lateral`).
- **Código:** `context/attack_paths.py` (reconstrução das cadeias com o salto, explorabilidade e nota); `context/tools.py` (`traverse` com a janela).
- **COGL:** `cogl/src/cogl/grammar/pattern.schema.yaml`, `keywords.yaml`, o servidor de linguagem e as páginas de referência (`cogl/docs/reference/pattern.md`).
- **Portal:** a tela de caminhos de ataque (`portal/web`).
- **Testes:** `tests/test_attack_paths.py` e os testes da COGL.
- **Dados sintéticos:** nenhum dado novo; o fluxo `flow-0004` já existe.
- **Sem migração:** as notas dos caminhos atuais não mudam.
