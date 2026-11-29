# Design

## Context

Ver `proposal.md` (Why) para a motivação. Restrições que moldam o desenho:

- Os alertas nascem no Google SecOps e partem de observáveis variados: IP, chave de acesso, service account, usuário, domínio. Os cenários seguem o MITRE ATT&CK.
- O ambiente é multicloud (AWS, GCP, Azure) e tem de tudo: VMs, Kubernetes, serverless, bancos gerenciados, buckets.
- Os times quase não usam Terraform nem tags. O vínculo entre recurso/projeto e unidade de negócio (BU) vive numa planilha.
- Fontes atuais: Snyk (SAST/SCA), Tenable Vulnerability Management e Tenable Cloud Security (CSPM), sistema interno de incidentes. O cadastro de riscos ainda não existe. A Tenable pode ser trocada pela Trend no futuro.
- O volume de achados é grande, e a busca (inclusive de incidentes parecidos) é requisito.

## Goals / Non-Goals

**Goals:**

- Validar a divisão de responsabilidades entre SecOps, grafo e Elastic com dados reais.
- Validar que o ID nativo do provedor funciona como chave canônica entre as fontes.
- Produzir a primeira versão da ontologia, pequena, e os critérios para fazê-la crescer.
- Deixar registradas as decisões de arquitetura para as changes seguintes.

**Non-Goals:**

- Modelagem formal em RDF/OWL, triple store ou SPARQL.
- Cobrir as três clouds e todos os cenários ATT&CK na primeira entrega.
- Copiar a telemetria do SecOps para outro armazenamento.

## Decisions

### D1. Três armazenamentos, cada um com uma pergunta

| Sistema | Pergunta que responde | Conteúdo |
|---|---|---|
| Google SecOps | O que aconteceu? | Eventos, detecções, histórico de atividade |
| Neo4j (grafo) | Como as coisas se ligam? | Recursos, identidades, escopos, repos, BUs e suas relações |
| Elastic | O que se sabe sobre cada coisa? | Achados, incidentes, riscos, histórico, busca |

*Por quê*: o Elastic não faz travessia de grafo (seria uma consulta por salto, em código) e o grafo é ruim em volume, agregação e busca em texto. O SecOps já guarda a telemetria; copiá-la seria caro e redundante.

*Alternativas consideradas*: só Elastic com índice de arestas (suficiente para 3-4 saltos fixos, mas a cadeia real tem 6-8 saltos e caminhos de identidade); só grafo com os achados como nós (pesado com o volume informado); agente descobrindo joins sozinho em índices crus (erra em silêncio).

### D2. Ontologia leve como contrato único

Um arquivo versionado em git declara tipos, chave canônica de cada tipo, relações permitidas, atributos herdáveis e definições semânticas (por exemplo, o que é "crítico"). Esse arquivo alimenta o mapeamento das fontes, os mappings do Elastic e o contexto do agente.

Tipos abstratos na linha de cima, provedores embaixo:

- `Resource` → `Compute` (VM, Workload, Funcao), `DataStore` (Banco, Bucket), `Network`
- `Identity` → `Humana`, `DeWorkload` (role, service account, service principal), `Credential`
- `Scope` (organização, pasta/OU, conta/projeto/assinatura), com pai e filho
- `Repository`, `Image`, `Service`, `BusinessUnit`
- `Finding` → `CodeFinding`, `PostureFinding`, `InfraVulnerability`
- `Incident`, `Risk`

*Por quê*: o agente e os padrões de investigação falam com os tipos abstratos; se é RDS ou Cloud SQL, quem sabe é o adaptador. Trocar um fornecedor vira trocar um adaptador.

*Alternativas consideradas*: pilha semântica completa (RDF, OWL, reasoner, SHACL, SPARQL), descartada como bagagem. Do conjunto ficam as ideias: um ID por coisa real, tipos e relações, validação na entrada, proveniência, regras pré-calculadas. Para vocabulário de campos, usar ECS; para nomes de relações, tomar emprestado do STIX onde couber.

### D3. Chave canônica é o ID nativo do provedor

ARN na AWS, nome completo de recurso no GCP, resource ID no Azure, sempre junto de `cloud.provider`. Para imagens de container, o digest (nunca a tag). CVE, CWE e técnicas ATT&CK são os IDs públicos compartilhados.

Endereços de rede são identificados por rede e valor (`vpc-x/10.0.0.1`), porque IPs privados se repetem entre redes. Um alerta que traz só o IP pode ser ambíguo e precisa da conta, do projeto ou da rede para ser resolvido.

*Por quê*: são únicos globalmente e já aparecem no CSPM, nos ativos da Tenable e nos logs. Evita inventar numeração própria.

### D4. Arestas com atributos, proveniência e validade

Toda relação guarda `source`, `since`, `until` e, quando inferida, `confidence`. Fatos não são apagados; ganham data de fim.

*Por quê*: IP de pod dura minutos, vulnerabilidades são corrigidas, e incidentes passados precisam ser reconstituídos. Por isso o modelo é grafo de propriedades, e não triplas puras.

### D5. Neo4j, com Cartography para o inventário

*Por quê*: o Cartography já monta o grafo de recursos e relações de AWS, GCP, Azure, Kubernetes e GitHub, e só grava em Neo4j. Cypher é a linguagem de grafo que os modelos escrevem melhor.

*Alternativas consideradas*: coletores próprios por cloud (um projeto inteiro); inventário da Tenable (amarra o inventário a um fornecedor que pode ser trocado); inventários nativos de cada provedor (três adaptadores). O Cartography não tem módulo para Snyk: os repos entram via GitHub e os achados do Snyk ficam só no Elastic.

### D6. Adaptadores por fonte

| Fonte | Caminho | Destino |
|---|---|---|
| Tenable Vulnerability Management | integração pronta do Elastic | Elastic |
| Tenable Cloud Security | adaptador próprio via API | Elastic (postura) e grafo (permissões) |
| Snyk | integração pronta do Elastic | Elastic |
| Clouds, Kubernetes, GitHub | Cartography | Neo4j |
| Planilha de BUs | adaptador simples | Neo4j |
| Incidentes (interno) | adaptador próprio | Elastic |
| Riscos (futuro) | nasce com os IDs canônicos | Elastic |
| Google SecOps | não é copiado | consultado ao vivo |

As integrações prontas do Elastic trazem fatos, não topologia. Não foi encontrada integração pronta para o Tenable Cloud Security.

### D7. Dono e BU por cascata, com nível de origem

Procura-se o dono no recurso; se não houver, no escopo (projeto/conta/assinatura); depois no agrupador (pasta/OU); depois na organização. O resultado é gravado com o nível de onde veio (`direto`, `escopo`, `agrupador`, `organizacao`). O casamento por nome é feito dentro do escopo (`projeto + nome`). O que não resolve vai para uma lista de pendências. A mesma cascata vale para ambiente, criticidade e classificação de dados.

O resultado é calculado na ingestão e gravado também nos achados do Elastic, para permitir agregação por BU.

Repositórios e imagens não estão na hierarquia de escopos. Eles herdam dono e BU dos recursos que executam o código, com nível de origem `execution`. Quando recursos de BUs diferentes executam o mesmo código, todos os valores são mantidos e o achado conta para cada uma dessas BUs. Sem isso, os achados de código ficam fora da agregação por BU. O dono herdado assim indica quem opera o código, que pode não ser quem o mantém.

*Por quê*: sem tags, a planilha é a única fonte, e ela é mais confiável no nível de projeto. Registrar o nível evita que a herança esconda a falta de dado.

### D8. Escada de correlação; inferência nunca vira fato

1. ID exato
2. Nome normalizado
3. Semelhança de texto dentro do mesmo escopo
4. Embedding, apenas para sugerir candidatos
5. Confirmação humana, que vira apelido permanente

Ligação inferida entra como aresta `fonte: inferido` com pontuação, e o agente a apresenta como hipótese.

*Por quê*: embedding mede proximidade de significado, então `api-01` e `api-02` ficam quase idênticos. Em resposta a incidente, uma correlação errada custa mais do que uma faltando. Embeddings ficam para busca por significado (incidentes parecidos, risco ↔ achado), e moram no Elastic.

### D9. O agente fala com ferramentas, guiado por padrões ATT&CK

Fluxo: ontologia (quais caminhos existem) → grafo (percorre e devolve IDs) → Elastic (busca fatos filtrando por esses IDs) → SecOps (atividade) → plano com a fonte de cada fato.

Ferramentas previstas: `resolve_observable`, `traverse`, `search_facts`, `incidentes_parecidos`, `atividade` (SecOps). Cada técnica ATT&CK aponta para um padrão de investigação declarado como dado: entidade de partida e saltos relevantes.

*Por quê*: o agente não monta joins; a correlação acontece no grafo e o Elastic recebe filtros simples. E como ele nunca fala direto com o armazenamento, trocar o que está por baixo não muda o agente.

### D10. Elo Recurso → Repo

Para containers: Repo → Pipeline → Imagem (digest) → Pod → Workload → Cluster, com as labels OCI de origem (`org.opencontainers.image.source` e `revision`) gravadas pelo pipeline. Para VM, serverless e serviços gerenciados não há ponte confiável hoje; o grafo registra "repo desconhecido" e o agente declara isso.

### D11. Etapa 1 com dados sintéticos

Sem conta de cloud disponível, a primeira etapa roda sobre dados gerados por um script determinístico (semente fixa), que seguem a ontologia e imitam os defeitos esperados dos dados reais: IP reatribuído entre pods, planilha com linhas que não casam, recursos sem dono direto, recurso sem repositório conhecido.

Na etapa 1:

- O gerador faz o papel dos adaptadores: já entrega os dados no modelo canônico. O mapeamento de fontes reais não é testado.
- O histórico de endereços (`HAS_ADDRESS` com `since` e `until`) fica no grafo e substitui a consulta ao SecOps. Com dados reais, a resolução de IP por horário deve vir dos logs.
- O Elasticsearch roda local, sem Kibana e sem as integrações prontas.
- As ferramentas são funções Python chamadas por um comando de terminal. O relatório é montado por código, sem modelo de linguagem, para que o resultado seja comparável com um gabarito.

*Por quê*: valida o que não depende de fornecedor (ontologia, padrões, travessia, divisão grafo e fatos, cascata, resolução temporal) e deixa pronto o esqueleto que a etapa 2 vai alimentar com dados reais.

*O que não prova*: cobertura do Cartography, casamento de IDs entre fontes reais, qualidade da planilha real. Dado sintético casa por construção, então a etapa 1 não diz nada sobre o esforço de resolução de entidades.

## Risks / Trade-offs

- [Dados sintéticos dão falsa confiança, porque casam por construção] → A etapa 1 só responde perguntas de modelo e fluxo; as perguntas de dados continuam atribuídas à etapa 2, e o relatório de descobertas mantém as duas listas separadas.

- [Cartography não cobre parte relevante do ambiente] → É a primeira pergunta do experimento; o plano B são os inventários nativos dos provedores.
- [IDs não batem entre grafo, Tenable e SecOps] → É a terceira pergunta do experimento; se não baterem, a escada de correlação (D8) passa a ser caminho principal e o esforço cresce.
- [Planilha desatualizada gera dono errado] → Nível de origem e data em toda ligação; lista de pendências; indicador de recursos resolvidos por nível.
- [Dois bancos para operar] → O agente só conhece ferramentas, então o armazenamento pode ser trocado ou reduzido depois.
- [Dado materializado fica velho] → O que muda rápido (atribuição de IP, estado do incidente) é consultado ao vivo.
- [O grafo concentra inventário, permissões e donos] → Acesso restrito ao time de segurança desde o experimento.
- [Escopo cresce antes de haver uma resposta útil] → Uma cloud e um cenário, ponta a ponta, antes de ampliar.

## Open Questions

- O módulo Tenable do Cartography atende a qual produto?
- As permissões efetivas (`pode acessar`) vêm melhor do Cartography ou do Tenable Cloud Security?
- Os registros de ativo do Tenable Vulnerability Management trazem o ID da instância na cloud nos nossos dados?
- Qual a ponte Recurso → Repo para VM, serverless e serviços gerenciados enquanto não houver tags?
