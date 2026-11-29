# Tasks

A ordem segue o plano de migração do `design.md`. Primeiro os adaptadores entram sem mudar o resultado, depois vem a descoberta e, por último, a aprovação e a avaliação.

## 1. Ontologia e normalizações como parâmetro

- [x] 1.1 Fazer `validar.carregar_ontologia`, `carregar_padrao` e `contexto.carga.carregar` aceitarem o diretório da ontologia, com `ontologia/` como padrão; verificar que os 47 testes do spike continuam passando
- [x] 1.2 Criar `ontologia/normalizacoes.py` com as funções de valor (`identidade`, `minusculas`, `url_repo`, `sem_prefixo_digest`) e de chave (`id`, `id_minusculo`, `ultimo_segmento`, `nome`) num registro fechado; verificar com testes unitários de cada função, incluindo os três formatos de `url_repo`

## 2. Adaptadores declarativos

- [x] 2.1 Acrescentar ao validador a checagem de `ontologia/adaptadores/*.yaml` (tipos, relações compatíveis com `de` e `para`, normalizações do registro, nomes locais de entidade); verificar com testes que um adaptador válido passa e que tipo inexistente, relação incompatível e normalização desconhecida falham com arquivo e campo na mensagem
- [x] 2.2 Implementar `contexto/adaptar.py`, que aplica um adaptador a documentos brutos e devolve os fatos canônicos, as arestas (com `fonte`, `desde`, `regra`, `proposta` e `ontologia_versao`) e as pendências de valor sem correspondência; verificar com testes unitários sobre documentos pequenos escritos no próprio teste
- [x] 2.3 Fazer o gerador gravar `dados/sintetico/brutos/` para `snyk`, `tenable_vm`, `tenable_cs` e `inventario_computacao` (D9), retirar do `grafo.json` as arestas `USA_IDENTIDADE` e deixar de gravar `achados.json`; verificar que a geração continua determinística
- [x] 2.4 Escrever à mão os adaptadores dessas quatro fontes e fazer a carga enviar os brutos para os índices `bruto-<fonte>` e construir `achados` e as arestas `USA_IDENTIDADE` pelos adaptadores; verificar que a carga termina com `"confere": true` e que os 47 testes do spike passam sem alteração
- [x] 2.5 Implementar `recarregar_fonte(fonte)` e a opção `--fonte` na carga (D13); verificar com teste de integração que retirar uma regra do adaptador e reprocessar a fonte remove as arestas daquela `regra` e mantém as contagens das outras fontes
- [x] 2.6 Atualizar `docs/spike/dados-sinteticos.md` e `docs/spike/ambiente.md` com as fontes brutas, os índices `bruto-*` e o papel dos adaptadores; verificar que os comandos documentados funcionam como escritos

## 3. Fonte nova e gabarito da descoberta

- [x] 3.1 Fazer o gerador gravar a fonte `fonte_x` (D9), sem adaptador, com o ID de workload em maiúsculas em `hx_ref`, o ID de banco em `dbx`, ligações de workloads e de uma função a bancos, e as armadilhas `nm` (nome que casa com `Repo` e `Workload`), `tier` (baixa cardinalidade) e `cnt` (número que não casa); verificar que a geração continua determinística
- [x] 3.2 Fazer o gerador gravar `descoberta_gabarito.json`, com as propostas esperadas, as armadilhas e o motivo esperado de cada descarte, calculado a partir do plano do gerador; verificar com teste que todo tipo e relação citados no gabarito existem na ontologia ou estão marcados como relação nova

## 4. Descoberta de mapeamentos

- [x] 4.1 Implementar o perfil de campos dos índices `bruto-*` (forma, distintos, ausência, amostra), lendo do Elasticsearch por `_mapping` e agregações; verificar com teste que `asset.cloud.instance_id` tem forma de ID de instância, que `tier` tem 2 distintos e que duas execuções dão o mesmo perfil
- [x] 4.2 Implementar `descoberta/limites.yaml` e o descarte por cardinalidade, com o motivo; verificar com teste que `tier` é descartado por cardinalidade e não gera proposta
- [x] 4.3 Implementar o índice de chaves do grafo (uma leitura por tipo, quatro funções de chave, chaves com mais de uma entidade marcadas como ambíguas) e o cálculo da taxa de casamento por tipo e normalização; verificar com teste que `asset.cloud.instance_id` casa com `MaquinaVirtual` só com `ultimo_segmento` e que `asset.ipv4` sai com valores ambíguos
- [x] 4.4 Implementar a decisão de mapeamento (proposta, candidato fraco, ambíguo, sem casamento) e o descarte de campos já mapeados no adaptador; verificar com teste que `fonte_x.hx_ref` gera proposta para `Computacao` (workloads e uma função) com `minusculas`, que `nm` sai ambíguo entre `Repo` e `Workload`, que `asset.uuid` sai sem casamento e que `project.name` do Snyk não é reproposto

## 5. Descoberta de relações

- [x] 5.1 Implementar os pares de entidades por documento (do adaptador e de propostas pendentes, com `depende_de`), o suporte e a cardinalidade nos dois sentidos; verificar com teste que o par `hx_ref` e `dbx` tem o suporte e a cardinalidade do gabarito
- [x] 5.2 Implementar a classificação do par como regra para relação existente ou relação nova, com o ancestral comum mais específico e o nome provisório vindo de `sugerir_nome`; verificar com teste que `fonte_x` gera uma relação nova de `Computacao` para `Banco` com os subtipos `Workload` e `Funcao` listados
- [x] 5.3 Verificar com teste de integração que a descoberta não altera o número de nós e arestas do grafo nem os índices

## 6. Propostas e aprovação

- [x] 6.1 Implementar a gravação das propostas em `propostas/<estado>/<id>.yaml` com ID derivado do conteúdo, `dados_ate`, assinatura da evidência, amostras, contraexemplos e impacto estimado; verificar com teste que duas descobertas seguidas produzem arquivos idênticos
- [x] 6.2 Implementar a validação do diff em memória e o estado `invalidas`; verificar com teste que uma proposta cujo diff cita tipo inexistente vai para `invalidas` com a mensagem do validador
- [x] 6.3 Implementar o comando `python3 -m descoberta` com `descobrir`, `listar` (em ordem de impacto) e `mostrar <id>`; verificar que `listar` põe primeiro a proposta com mais achados abertos que ganham BU
- [x] 6.4 Implementar `descoberta.teste.preparar` e `descartar` (D12) e o parâmetro `proposta` em `resolver_observavel`, `percorrer` e `buscar_fatos`, com o filtro numa função única; verificar com testes de integração que a investigação sem proposta não vê nenhum dado `em_teste`, que com o ID de uma proposta vê só os dela entre duas em teste, e que o descarte não deixa nada
- [x] 6.5 Implementar `descoberta.decisao.aprovar` (D7: exige revisor com nome e e-mail; para relação nova, exige o nome final; recusa proposta com `depende_de` pendente), com regravação do adaptador, edição textual da ontologia no marcador, subida de versão e `ontologia/historico.yaml`; verificar com testes sobre uma cópia da ontologia que os comentários continuam lá, que a versão sobe só quando a ontologia muda e que aprovar sem nome de relação não altera nada
- [x] 6.6 Implementar a trava e o commit automático (D14) dentro de `aprovar`, com reversão dos arquivos quando o commit falha e recusa em repositório sem commits; verificar com testes num repositório git temporário que o commit tem o revisor como autor e só os arquivos da decisão, que arquivos modificados fora da decisão continuam fora do commit, e que duas aprovações em paralelo geram dois commits
- [x] 6.7 Ligar o reprocessamento da fonte (D13) ao fim de `aprovar`, transformando os dados `em_teste` da proposta em definitivos; verificar com teste de integração que, depois de aprovar, a investigação sem proposta enxerga a mudança e as outras fontes mantêm as contagens
- [x] 6.8 Implementar `descoberta.decisao.rejeitar` (com motivo, commit, descarte dos dados em teste) e o filtro por assinatura de evidência; verificar com teste que a proposta rejeitada não volta na descoberta seguinte e volta se a evidência mudar
- [x] 6.9 Expor no comando `python3 -m descoberta` as ações `testar`, `descartar-teste`, `aprovar --revisor "Nome <email>" [--nome-relacao]` e `rejeitar --revisor --motivo`, chamando as funções de biblioteca; verificar que o comando aprova uma proposta do gabarito e gera o commit
- [x] 6.10 Documentar o ciclo em `docs/descoberta.md` (fontes brutas, limites, leitura de uma proposta, teste isolado, aprovar, rejeitar, desfazer com revert e reprocessamento da fonte); verificar que os comandos documentados funcionam como escritos

## 7. Integração e avaliação

- [x] 7.1 Verificar com teste de integração o ciclo da fonte nova: pôr em teste e aprovar o mapeamento de `hx_ref` e a relação nova com nome final, e confirmar que as arestas novas existem como definitivas com `proposta` e `ontologia_versao`, e que um padrão de teste percorre a relação sem código novo
- [x] 7.2 Implementar `python3 -m descoberta avaliar` (D10), que remove numa cópia da ontologia `USA_IDENTIDADE`, a sua regra e o mapeamento de `project.name`, recarrega, descobre, compara com o gabarito, mede tempo e memória e restaura o estado normal mesmo em caso de erro; verificar que o relatório mostra as duas mudanças redescobertas, as armadilhas com o motivo certo e o número de propostas falsas
- [x] 7.3 Verificar com teste de integração que, na cópia da avaliação, a investigação do cenário do IP com a proposta que recria `USA_IDENTIDADE` em teste encontra a identidade e o alcance do gabarito, e que sem a proposta não encontra
- [x] 7.4 Registrar em `docs/spike/descobertas.md` uma seção sobre a descoberta: acertos, propostas falsas, armadilhas, tempo e memória, e o que precisa mudar para o volume real; verificar que cada resultado tem número ou está marcado como não medido, com o motivo

## Workflow follow-up

- Arquivar a change depois que as propostas e a avaliação forem revisadas.
- Recalibrar `descoberta/limites.yaml` quando a etapa 2 do spike trouxer dados reais da Tenable e do Snyk.
