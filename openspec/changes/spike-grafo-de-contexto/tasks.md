# Tasks

O experimento tem duas etapas (ver `proposal.md`). A etapa 1 usa dados sintéticos e o cenário do IP; a etapa 2 depende de uma conta de cloud.

As descobertas são registradas em `docs/spike/descobertas.md`, com as perguntas da etapa 1 e da etapa 2 em listas separadas.

# Etapa 1: dados sintéticos, cenário do IP

## 1. Ambiente local

- [x] 1.1 Criar `.env.example` com os nomes das variáveis necessárias e `.gitignore` cobrindo `.env`; verificar que nenhum segredo aparece em `git status`
- [x] 1.2 Criar `docker-compose.yml` com Neo4j 5.23 ou superior, com senha e porta acessível só localmente; verificar que o Neo4j Browser abre e exige autenticação
- [x] 1.3 Acrescentar ao `docker-compose.yml` um Elasticsearch de nó único, com senha e porta acessível só localmente; verificar que uma consulta sem senha é recusada e com senha responde

## 2. Ontologia e padrões de investigação

- [x] 2.1 Escrever `ontologia/ontologia.yaml` com os tipos abstratos, a chave canônica de cada tipo, as relações e os atributos herdáveis de `design.md` (D2 a D4); verificar que o arquivo carrega como YAML válido
- [x] 2.2 Escrever em `ontologia/padroes/T1078.004.yaml` o padrão de investigação de chave comprometida (entidade de partida e saltos); verificar que cada salto corresponde a uma relação existente na ontologia
- [x] 2.3 Acrescentar à ontologia as relações que o cenário do IP exige (cluster do workload, identidade usada pela computação) e ao validador o encadeamento e o sentido dos saltos; verificar que `python3 ontologia/validar.py` passa e acusa um encadeamento inválido
- [x] 2.4 Escrever `ontologia/padroes/T1071.yaml`, que parte de um endereço de rede com horário; verificar com o validador que cada salto existe na ontologia

## 3. Dados sintéticos

- [x] 3.1 Escrever o gerador determinístico de dados sintéticos (grafo, fatos, planilha de BUs e gabarito do cenário), com recursos em duas clouds e os defeitos previstos em `design.md` (D11); verificar que duas execuções produzem arquivos idênticos e que todo nó e aresta gerado usa um tipo ou relação da ontologia
- [x] 3.2 Documentar em `docs/spike/dados-sinteticos.md` o que é gerado, os defeitos plantados e o que os dados não provam; verificar que o comando documentado gera os arquivos

## 4. Carga, cascata e fatos

- [x] 4.1 Implementar a cascata de dono e BU (recurso, escopo, agrupador, organização) com nível de origem e lista de pendências; verificar com testes unitários de um caso por nível, do caso sem dono e de uma linha de planilha sem correspondência
- [x] 4.2 Implementar a carga do grafo no Neo4j com rótulos da hierarquia de tipos e propriedades de aresta; verificar que a contagem de nós e arestas no Neo4j é igual à dos arquivos gerados
- [x] 4.3 Implementar a carga dos fatos no Elasticsearch, com dono e BU gravados em cada achado; verificar que a contagem por índice é igual à dos arquivos e que uma agregação de achados por BU responde

## 5. Ferramentas e cenário ponta a ponta

- [x] 5.1 Implementar `resolver_observavel` para endereço de rede com horário; verificar com teste que um IP reatribuído resolve para o recurso certo em cada horário e que um IP desconhecido devolve vazio
- [x] 5.2 Implementar `percorrer`, que executa qualquer padrão de `ontologia/padroes/` no grafo sem código específico por cenário; verificar com teste que os saltos do T1071 devolvem os IDs do gabarito
- [x] 5.3 Implementar `buscar_fatos`, que filtra o Elasticsearch pelos IDs vindos da travessia; verificar com teste que os achados, riscos e incidentes devolvidos são os do gabarito
- [x] 5.4 Implementar o comando de investigação que recebe IP e horário e produz o relatório com a fonte e o nível de origem de cada fato; verificar que o relatório do cenário contém máquina, ambiente, cloud, código, identidade, achados e riscos do gabarito
- [x] 5.5 Documentar em `docs/spike/ambiente.md` os comandos para subir o ambiente, gerar, carregar, investigar e testar; verificar que os comandos funcionam como escritos

## 6. Conclusão da etapa 1

- [x] 6.1 Registrar em `docs/spike/descobertas.md` a resposta às cinco perguntas da etapa 1 e o que precisa mudar no desenho; verificar que cada pergunta tem resposta ou está marcada como não respondida, com o motivo
- [x] 6.2 Incluir a rede na chave de `EnderecoRede` e aceitar a rede no resolver e no comando de investigação; verificar com teste que o mesmo IP em duas redes vira dois endereços e que, com a rede ou o escopo informado, a travessia parte do endereço sem precisar fixar o recurso
- [x] 6.3 Derivar BU e dono de repositórios e imagens a partir dos recursos que executam o código, com nível de origem `execucao` e todos os valores quando divergem; verificar com testes unitários (concordância, divergência, código sem execução) e que nenhum achado aberto de repositório ou imagem fica sem BU nos dados sintéticos

# Etapa 2: dados reais (depende de uma conta de cloud)

## 7. Acessos

- [ ] 7.1 Escolher a conta AWS do experimento e o incidente passado de chave comprometida que servirá de caso de teste; verificar que ambos estão anotados em `docs/spike/descobertas.md`
- [ ] 7.2 Obter credencial somente leitura na conta AWS escolhida e verificar com `aws sts get-caller-identity` que ela responde e não tem permissão de escrita
- [ ] 7.3 Obter chaves de API somente leitura de Tenable Vulnerability Management e Snyk e verificar com uma chamada de listagem em cada API
- [ ] 7.4 Definir o ambiente de teste do Elastic com Kibana (um existente ou o local ampliado) e verificar que o Kibana abre e aceita instalar integrações

## 8. Grafo de inventário com Cartography

- [x] 8.1 Escrever `ontologia/mapeamento-cartography.md` ligando cada rótulo e relação do Cartography usados no experimento a um tipo da ontologia; verificar que todo tipo usado no cenário tem mapeamento ou está marcado como lacuna
- [ ] 8.2 Executar o Cartography contra a conta AWS e verificar que a sincronização termina sem erro e que `MATCH (n) RETURN labels(n), count(*)` devolve nós
- [ ] 8.3 Comparar a contagem de recursos por tipo no grafo com a do console ou do AWS Config (EC2, IAM, S3, RDS, Lambda, EKS) e registrar a tabela de cobertura em `docs/spike/descobertas.md`
- [ ] 8.4 Executar os módulos de Kubernetes e GitHub do Cartography para um cluster e uma organização e verificar que pods, imagens e repositórios aparecem no grafo
- [ ] 8.5 Testar o módulo Tenable do Cartography e registrar a qual produto ele atende e quais dados traz
- [ ] 8.6 Conferir os pontos marcados em `ontologia/mapeamento-cartography.md` contra o grafo real e corrigir o arquivo; verificar que nenhuma linha continua marcada como a conferir

## 9. Planilha real e cascata

- [ ] 9.1 Carregar a planilha real de BUs no grafo com `fonte` e data; verificar com uma consulta que as linhas de projeto ou conta viraram arestas e que as linhas sem correspondência foram listadas como pendências
- [ ] 9.2 Medir a parcela de recursos reais resolvida em cada nível da cascata e registrar o resultado em `docs/spike/descobertas.md`

## 10. Fatos reais e teste do ID canônico

- [ ] 10.1 Instalar a integração de Tenable Vulnerability Management e verificar que os fluxos de ativos e vulnerabilidades recebem documentos
- [ ] 10.2 Instalar a integração do Snyk e verificar que o fluxo de issues recebe documentos com o projeto de origem
- [ ] 10.3 Verificar se os ativos da Tenable trazem o ID da instância na cloud e medir quantos casam por ID exato com nós do grafo; registrar a taxa
- [ ] 10.4 Verificar se os projetos do Snyk casam com os repositórios do grafo e registrar a taxa e a regra de casamento usada
- [ ] 10.5 Comparar os identificadores de um alerta real do SecOps com os do grafo e registrar se batem sem transformação

## 11. Cadeia do repositório ao cluster

- [ ] 11.1 Percorrer no grafo real Repo, Imagem (digest), Pod, Workload e Cluster para um serviço conhecido e registrar quais elos existem e quais faltam
- [ ] 11.2 Verificar se as imagens do serviço carregam as labels OCI de origem e registrar o que seria preciso mudar no pipeline para gravá-las

## 12. Cenário de chave comprometida com dados reais

- [ ] 12.1 Executar o padrão T1078.004 para o incidente de teste e salvar consultas e resultados em `docs/spike/cenario-T1078.004.md`
- [ ] 12.2 Comparar o resultado com o que foi apurado no incidente real e registrar o que foi encontrado, o que faltou, e o número de saltos e consultas
- [ ] 12.3 Comparar as permissões efetivas calculadas pelo Cartography com as do Tenable Cloud Security para a identidade do incidente e registrar qual fonte é mais completa

## 13. Conclusão do experimento

- [ ] 13.1 Fechar `docs/spike/descobertas.md` com a resposta às perguntas da etapa 2, a recomendação de seguir, ajustar ou abandonar o desenho, e a lista de changes seguintes; verificar que cada pergunta tem resposta ou está marcada como não respondida, com o motivo
- [ ] 13.2 Atualizar `design.md` com as decisões confirmadas ou revistas e remover das perguntas em aberto as que foram respondidas; verificar com `openspec validate spike-grafo-de-contexto`

## Workflow follow-up

- Arquivar a change depois que as descobertas forem revisadas.
- Desligar o ambiente do experimento e revogar as credenciais de leitura emitidas para ele.
