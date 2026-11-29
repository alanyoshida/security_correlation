# Design

## Context

A motivação está em `proposal.md`. Os requisitos estão nas quatro specs em `specs/`.

Como está hoje, depois da etapa 1 de `spike-grafo-de-contexto`:

- **Não existe camada de adaptador.** O gerador já grava os fatos no formato canônico, com `contexto.alvo.id` preenchido, e `contexto/carga.py` (que diz no cabeçalho que "faz o papel dos adaptadores") só copia esses documentos. Sem adaptador declarativo, uma proposta aprovada não teria onde ter efeito.
- **`ontologia.yaml` é escrita à mão e cheia de comentários.** O PyYAML, já usado no projeto, perde os comentários ao regravar o arquivo.
- **A carga substitui tudo.** Ela apaga e recria o grafo e os índices. O Neo4j community tem um banco só.
- **As ferramentas de investigação já são genéricas.** `percorrer` e `buscar_fatos` leem a ontologia e os padrões em tempo de execução. Uma relação nova com arestas no grafo já é percorrível sem código novo.
- **Os 47 testes do spike** servem de regressão e precisam continuar passando.

## Goals / Non-Goals

**Goals:**

- Ciclo completo nos dados sintéticos: fonte bruta no Elastic, descoberta, proposta, aprovação, carga e investigação.
- Resultado determinístico, para que a avaliação contra o gabarito possa ser um teste.
- Toda decisão humana fica num diff revisável no git.

**Non-Goals:**

- Desempenho no volume real. O desenho mantém os IDs do grafo em memória; isso é medido, não otimizado.
- Interface gráfica de revisão e teste. Ela fica na change `portal-de-ontologia`, que usa as funções de biblioteca desta change. Aqui a revisão é pelo comando e pelo relatório no terminal.
- Mudar como incidentes e riscos são carregados. Eles vêm de sistemas internos e continuam canônicos.
- Descoberta sobre o grafo vindo do Cartography. O grafo continua sendo o `grafo.json` sintético.

## Decisions

### D1. Adaptador é YAML gerenciado pela ferramenta, um por fonte

Formato de `ontologia/adaptadores/<fonte>.yaml`:

```yaml
fonte: snyk
indice: bruto-snyk
fato: {tipo: AchadoDeCodigo, id: issue.id, estado: issue.status}
entidades:
  alvo:                       # nome local, usado pelas regras
    campo: project.name
    tipo: Repo
    normalizacao: {valor: url_repo, chave: id}
    proposta: null            # ou o id da proposta que criou esta linha
relacoes: []                  # [{id, de: <entidade>, rel: <RELACAO>, para: <entidade>, proposta}]
```

- **Duas formas de fonte.** Um adaptador com `fato` produz documentos de fato, e a entidade `alvo` vira `contexto.alvo`. Um adaptador sem `fato` é de inventário e só produz arestas.
- **Comentários.** A ferramenta regrava o arquivo, então comentários se perdem. O texto livre vai no campo `descricao`.

Alternativa considerada: código Python por fonte. Foi descartada porque uma proposta aprovada teria de virar código, e o revisor não teria um diff de dados.

### D2. Normalização em duas metades, valor e chave

Casar `i-0abc` com `arn:aws:ec2:...:instance/i-0abc` não é uma transformação do valor sozinho, porque região e conta não estão no valor. Por isso a normalização tem duas metades:

- **Função de valor**, aplicada ao campo bruto: `identidade`, `minusculas`, `url_repo` (aceita `org/repo`, `git@...` e `https://.../repo.git`) e `sem_prefixo_digest`.
- **Função de chave**, que indexa as entidades do grafo: `id`, `id_minusculo`, `ultimo_segmento` (último trecho do ID depois de `/` ou `:`) e `nome`.

Há casamento quando `valor(v)` existe no índice `chave` de um tipo. Uma chave que aponta para mais de uma entidade conta como valor ambíguo, nunca como acerto.

- **Lista fechada.** As duas listas ficam num registro único em `ontologia/normalizacoes.py`, que o validador consulta.
- **Teste.** As combinações são poucas (4 × 4), e a descoberta testa todas.

Alternativa considerada: expressões regulares livres no adaptador. Foram descartadas porque tornariam a proposta difícil de revisar e de garantir.

### D3. Descoberta lê do Elastic e do Neo4j sem escrever

- **Leitura das fontes.** O perfil usa `_mapping` e agregações: `cardinality` para os distintos, `missing` para a ausência e `composite` para listar os valores distintos, com no máximo 10.000 por campo.
- **Leitura do grafo.** Os IDs e nomes de cada tipo são lidos uma vez do Neo4j e indexados pelas quatro funções de chave.
- **Campos candidatos.** Só campos `keyword` ou texto com subcampo `keyword` entram. Números longos também entram, convertidos para texto, porque IDs de conta são numéricos.
- **Sem escrita.** A descoberta não grava nada nos armazenamentos; só escreve arquivos em `propostas/`.

### D4. Limites configuráveis com valores iniciais

Ficam em `descoberta/limites.yaml`:

| Limite | Valor inicial | Uso |
|---|---|---|
| `min_distintos` | 3 | abaixo disso o campo é descartado (com 5, o `project.name` do Snyk, que só tem 4 repositórios, seria descartado) |
| `min_razao_distintos` | 0,05 | distintos ÷ documentos |
| `taxa_proposta` | 0,80 | casamento mínimo para propor |
| `taxa_fraca` | 0,30 | abaixo disso o campo nem é citado |
| `suporte_min` | 5 | documentos casados para propor relação |

A ambiguidade é declarada quando um segundo tipo também passa de `taxa_proposta`. Os valores são palpites para os dados sintéticos e serão recalibrados com dados reais.

### D5. Relação é descoberta entre entidades já mapeadas

- **Candidatos.** São os pares de entidades do mesmo documento: as do adaptador mais as de propostas de mapeamento pendentes. Uma proposta de relação que depende de um mapeamento pendente registra `depende_de`, e não pode ser aprovada antes do mapeamento.
- **Tipos do par.** São os tipos efetivos das entidades casadas. Origem e destino são o ancestral comum mais específico de cada lado.
- **Relação existente ou nova.** Se alguma relação aceita o par e o grafo já a usa entre os tipos observados (ou ainda não tem aresta dela), a proposta é uma regra para ela; senão, é uma relação nova com o nome provisório `LIGA_<DE>_<PARA>`. A exigência de uso veio da primeira avaliação: só pela compatibilidade de tipos, "computação usa identidade" foi encaixado em `ACESSA` ao contrário.
- **Cardinalidade.** É medida nos dois sentidos, contando os distintos do outro lado para cada valor.

Alternativa considerada: descobrir relação por valores iguais entre fontes diferentes, sem documento comum. Fica para depois: gera muito mais coincidência e não é necessária para os casos do gabarito.

### D6. Proposta é YAML em `propostas/`, com ID derivado do conteúdo

- **Onde fica.** Em `propostas/<estado>/<id>.yaml`, onde o estado é `pendentes`, `aprovadas`, `rejeitadas` ou `invalidas`.
- **ID.** É um hash curto de fonte, espécie, campos, tipos e normalização. A mesma descoberta produz o mesmo ID.
- **Sem horário de geração.** O arquivo não guarda quando foi gerado, para não mudar a cada execução; guarda `dados_ate`, o maior `@timestamp` lido.
- **Assinatura da evidência.** É um hash das taxas arredondadas para 2 casas e do suporte. Uma proposta rejeitada só volta se a assinatura mudar.
- **Validador antes da revisão.** A descoberta aplica o diff numa cópia em memória e roda o validador. Se ele falha, a proposta vai para `invalidas`, com o erro.

### D7. Aprovação por função de biblioteca, edição cirúrgica da ontologia

A decisão mora em `descoberta/decisao.py`, nas funções `aprovar(id, revisor, nome_relacao=None)` e `rejeitar(id, revisor, motivo)`. O `revisor` traz nome e e-mail. Quem chama é o comando `python3 -m descoberta aprovar <id> --revisor "Nome <email>" [--nome-relacao X]` ou o portal, com a pessoa autenticada. A aprovação vale na hora: não existe PR nem passo de merge.

A ordem dentro de `aprovar` é esta:

1. Trava (D14).
2. Valida o diff.
3. Grava os arquivos.
4. Faz o commit (D14).
5. Reprocessa a fonte (D13).
6. Solta a trava.

Se a gravação ou o commit falham, os arquivos voltam ao conteúdo anterior. Se o reprocessamento falha depois do commit, a aprovação continua valendo: o erro é informado e o reprocessamento pode ser repetido com `python3 -m contexto.carga --fonte <fonte>`.

- **Adaptador.** A ferramenta regrava o arquivo inteiro (D1).
- **Ontologia, sem perder comentários:**
  - A relação nova é acrescentada em texto logo depois do marcador `# --- Aprovadas por proposta ---`, no fim da lista `relacoes`.
  - A linha `versao:` é trocada.
  - O histórico vai para `ontologia/historico.yaml`, que é gerenciado pela ferramenta.
  - Depois da edição, o arquivo é relido e validado. Se falhar, nada é gravado.
- **Versão.** Uma relação nova sobe a versão menor. Mudança só no adaptador não mexe na versão da ontologia (spec `propostas-de-ontologia`).
Alternativas consideradas:

- **Gerar a ontologia inteira a partir de um formato sem comentários.** Foi descartada porque perderia os comentários que explicam as decisões.
- **Aprovação por PR, valendo no merge.** O usuário a descartou em favor da gravação direta. O git continua guardando o histórico por causa do commit automático.

### D8. Aresta de regra aprovada é fato da fonte, não inferência

Quem diz que o workload usa a identidade é a fonte. A inferência estava no mapeamento, e uma pessoa a aprovou. Por isso a aresta grava:

- `fonte`: o nome da fonte;
- `regra`: o id da regra no adaptador;
- `proposta`: a proposta de origem, se houver;
- `ontologia_versao`: a versão carregada.

Ela não grava `confianca`. Para desfazer, basta reverter o commit da aprovação e reprocessar a fonte.

Aresta de proposta em teste grava também `estado: em_teste` (D12). Uma aresta definitiva não tem `estado`.

### D9. Dados sintéticos brutos e o que passa pelos adaptadores

O gerador passa a gravar `dados/sintetico/brutos/<fonte>.json`, e a carga os envia para os índices `bruto-<fonte>`.

| Fonte | Campos principais | Papel |
|---|---|---|
| `snyk` | `project.name` = `org-sintetica/api-checkout`, `issue.*`, `org.slug` | achados de código; casa com `Repo` por `url_repo` |
| `tenable_vm` | `asset.uuid`, `asset.cloud.instance_id` = `i-…`, `asset.ipv4` | achados de infra; casa por `ultimo_segmento`; o UUID não casa com nada; o IP é ambíguo entre redes |
| `tenable_cs` | `resource.id` (ARN, nome completo GCP) | achados de postura; casa por `id` |
| `inventario_computacao` | `compute_id`, `principal` | inventário que traz `USA_IDENTIDADE`, retirado do `grafo.json` |
| `fonte_x` | `hx_ref` (ID de workload em maiúsculas), `dbx` (ID de banco), `nm` (nome curto), `tier`, `cnt` | fonte nova, sem adaptador; esconde um ID e uma relação que a ontologia não tem |

- **Achados.** Os achados de `achados.json` deixam de ser gerados prontos. O índice `achados` é construído pelos adaptadores, com os mesmos IDs de antes, e os testes do spike são a prova de que nada mudou.
- **Adaptadores iniciais.** Os de `snyk`, `tenable_vm`, `tenable_cs` e `inventario_computacao` são escritos à mão. O de `fonte_x` não existe: é o que a descoberta tem de propor.
- **Gabarito.** `descoberta_gabarito.json` lista as propostas esperadas e as armadilhas:
  - o mapeamento de `fonte_x.hx_ref` para `Computacao`, porque o campo traz workloads e uma função;
  - a relação nova de `Computacao` para `Banco` (o `fonte_x` liga workloads e funções a bancos);
  - `nm` ambíguo;
  - `tier` e `cnt` descartados;
  - `asset.uuid` sem casamento.

### D10. Avaliação "tirar e redescobrir" usa cópia da ontologia

O comando `python3 -m descoberta avaliar` faz o seguinte:

1. Copia `ontologia/` para o scratch.
2. Remove `USA_IDENTIDADE` da cópia, junto com a regra que a usa, e o mapeamento de `project.name` do adaptador do Snyk.
3. Recarrega os armazenamentos com essa cópia.
4. Roda a descoberta.
5. Compara as propostas com o gabarito.
6. Recarrega os armazenamentos com a ontologia normal.

- **Ontologia como parâmetro.** A carga e o validador passam a receber o diretório da ontologia, que hoje é fixo.
- **Bancos compartilhados.** A avaliação usa os mesmos bancos locais. Por isso ela termina, mesmo em caso de erro, restaurando o estado normal.

### D11. Nome de relação nova: ponto de extensão, sem LLM nesta change

A função `sugerir_nome(proposta)` devolve o nome provisório determinístico. Um LLM pode ser ligado ali depois, para sugerir nome e descrição. Em qualquer caso, o nome final é obrigatório na aprovação (spec `propostas-de-ontologia`).

### D12. Teste isolado por marcação, filtrado nas ferramentas

`descoberta.teste.preparar(id)` aplica o diff da proposta numa cópia em memória da ontologia e do adaptador e roda o adaptador só sobre a fonte da proposta.

- **No grafo,** grava as arestas novas com `estado: em_teste` e `proposta: <id>`.
- **Nos índices,** grava os fatos que ganham alvo como cópias com `contexto.estado_carga: em_teste` e `contexto.proposta: <id>`.

O filtro fica num lugar só, nas três ferramentas, que ganham o parâmetro `proposta=None`:

- **Grafo:** toda consulta de travessia passa a exigir `r.estado IS NULL OR r.proposta = $proposta`.
- **Elasticsearch:** `buscar_fatos` exclui `estado_carga = em_teste`, a não ser os documentos da proposta informada. Quando a proposta muda o alvo de um fato existente, a cópia em teste substitui o original só nessa busca.
- **Descarte:** `descoberta.teste.descartar(id)` apaga tudo o que tem `proposta: <id>` e `estado: em_teste`. A rejeição chama o descarte.

Alternativas consideradas:

- **Sobreposição de arestas na consulta.** Foi descartada porque travessias de profundidade variável sobre arestas que vêm como parâmetro ficam difíceis.
- **Neo4j de teste à parte.** Foi descartada porque copiar o grafo a cada teste é lento.

### D13. Reprocessamento de uma fonte só

`contexto.carga.recarregar_fonte(fonte)`:

1. Apaga as arestas com `fonte = <fonte>`, incluindo as que estão em teste com propostas já aprovadas.
2. Apaga os fatos com `event.dataset = <fonte>`.
3. Reaplica o adaptador vigente.
4. Refaz a herança de BU dos fatos daquela fonte.

Duas coisas ficam como estão:

- A cascata de dono e BU dos recursos, que só muda com a planilha.
- As arestas derivadas da execução (`derivado_da_execucao`). Essas são recalculadas só quando a fonte reprocessada cria ou remove arestas `EXECUTA` ou `CONSTRUIDA_DE`.

A carga completa continua existindo para a primeira carga e para a avaliação (D10).

### D14. Trava e commit

Uma trava de arquivo em `propostas/.trava` serializa as decisões. O commit é feito pelo `git`, sem biblioteca:

- `git commit --only -- <arquivos>`, com `--author "<revisor>"` e a mensagem `ontologia: aprova <id> (<espécie>)`. O `--only` garante que nada além dos arquivos da decisão entre no commit, mesmo que outros arquivos estejam no stage.
- Se o repositório não tem nenhum commit, a decisão é recusada com uma mensagem pedindo o commit inicial.
- O committer é a conta que roda o processo; o autor é quem aprovou.

## Risks / Trade-offs

- **[Coincidência de valores gera proposta falsa]** → Descarte por cardinalidade, limite de taxa, ambiguidade declarada e contraexemplos na proposta. A avaliação mede as propostas falsas.
- **[Normalização `ultimo_segmento` casa demais]** → Toda chave com mais de uma entidade conta como ambígua. O revisor vê os contraexemplos.
- **[IDs do grafo em memória não escalam]** → Aceito nesta change. O tempo e a memória da descoberta vão para o relatório, para dimensionar a versão real (por exemplo, consultas em lote ao Neo4j por índice).
- **[A avaliação apaga e recarrega os bancos locais]** → Restauração garantida no fim, e o efeito fica documentado em `ambiente.md`. Os dados são sintéticos e regeneráveis.
- **[Edição textual da ontologia pode corromper o arquivo]** → A ferramenta relê e valida antes de gravar, e o diff é revisado no git.
- **[Fadiga de aprovação]** → Ordem por impacto e o limite `taxa_proposta`, que é conservador.
- **[Aprovação direta, com um aprovador só, vale na hora]** → Validação do diff, teste isolado antes da decisão e, no portal, recusa quando um caso com gabarito falha, a não ser que haja justificativa. Para desfazer, há o revert do commit seguido do reprocessamento da fonte.
- **[Um filtro esquecido numa consulta expõe dados em teste]** → As consultas das ferramentas passam por uma função única que acrescenta o filtro, e um teste procura arestas `em_teste` em toda travessia feita sem proposta.
- **[Reprocessamento parcial deixa o estado inconsistente]** → O commit é feito antes do reprocessamento, que pode ser repetido sozinho. A carga completa continua sendo o último recurso.
- **[Mover os achados para adaptadores muda o caminho da carga]** → Os 47 testes do spike rodam antes de qualquer descoberta, e as contagens por índice têm de bater.

## Migration Plan

1. Introduzir os adaptadores e as fontes brutas sem mudar o resultado: a carga passa a construir `achados` e `USA_IDENTIDADE` pelos adaptadores, e os 47 testes continuam passando.
2. Acrescentar a descoberta, as propostas, o teste isolado e a aprovação. A aprovação exige que o repositório já tenha um commit inicial.
3. Para voltar atrás, reverter o commit de uma aprovação e reprocessar a fonte.

## Open Questions

- **Limites com dados reais.** Os valores de D4 serão recalibrados na etapa 2 do spike, quando houver dados reais da Tenable e do Snyk.
