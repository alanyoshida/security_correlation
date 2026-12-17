# Roteiro: uma investigação completa no portal

Este roteiro percorre o fluxo inteiro do portal sobre o cenário sintético, do alerta à resposta do agente. Leva cerca de 30 minutos. Os resultados esperados foram conferidos pela API em 30/11/2026, com a carga normal de `data/synthetic`: 168 achados e, na contagem atualizada em 17/12/2026, 166 nós. São 132 do inventário; a internet e as duas portas de entrada da exposição; os dois destinos externos dos fluxos; o snapshot e o backup do `db-pagamentos`; o pote de ouro; e 26 da configuração de identidade (5 provedores, 12 pessoas, 3 políticas e 6 roles de SSO).

## O alerta

> O IDS da VPC `vpc-pagamentos-prod` registrou, em **20/11/2026 às 03:12 UTC**, tráfego de comando e controle (técnica **T1071**, protocolo de camada de aplicação) saindo do endereço **10.20.3.17**.
>
> Perguntas do analista: quem era esse IP naquele horário, quem é o dono, a que dados ele alcança e quais vulnerabilidades e incidentes já conhecidos estão no caminho.

## Os conceitos

Antes do passo a passo, o vocabulário que o portal usa. Cada passo do roteiro volta a um destes conceitos.

### Duas bases, dois papéis

O projeto guarda os dados em dois lugares, cada um com uma função:

- **O grafo (Neo4j)** guarda **o que existe e como se liga**: recursos, contas, identidades, imagens, repositórios, donos. É onde a correlação acontece.
- **O Elasticsearch** guarda **o que foi observado sobre essas coisas**: os achados do Snyk e do Tenable, os riscos, os incidentes, os fluxos de rede e os acessos a dados. São muitos documentos, que mudam todo dia.

Logs e eventos nunca entram no grafo: eles crescem com o volume, e o grafo cresce só com o número de coisas que existem. O documento guarda os IDs dos nós, e a investigação junta os dois na hora da consulta.

Duas verificações mantêm essa divisão:

- **Na validação:** um adaptador de log de eventos, isto é, cujo fato declara `actor`, não pode declarar relações do grafo. O validador recusa.
- **Depois da carga:** `python3 -m context.storage_check` conta os nós por tipo, as arestas por relação e os documentos de cada índice de fatos. Ele avisa em dois casos:
  - quando as arestas de uma relação, divididas pelo maior entre o número de origens distintas e o de destinos distintos, passam de 20. É o sinal de arestas repetidas entre os mesmos nós, como uma aresta por evento. Um nó que concentra a estrutura, como a `Internet` com as arestas `EXPOSES`, fica perto de 1 e não avisa. A média por origem e o máximo aparecem só como informação;
  - quando os destinos externos dos fluxos (`ExternalEndpoint`) passam de 25% dos nós.

  O resultado também aparece no resumo da carga, em `storage`, e o CI falha se o cenário sintético passar de um limite.

Para ver o pipeline diante de logs reais sem esperar os dados da empresa, `experiments/public-datasets/` carrega bases públicas de pesquisa num Neo4j e num Elasticsearch separados, com as instruções no [relatório](../experiments/public-datasets/RELATORIO.md). Nada dessas bases entra no repositório nem vai a um modelo de linguagem.

O grafo responde "quem é e com quem se liga". O Elasticsearch responde "o que já se sabe de ruim sobre ele".

### Entidade (nó)

Uma coisa do ambiente que tem identidade própria e aparece no grafo como um nó: um deployment, uma conta AWS, uma role do IAM, uma imagem de contêiner, um repositório, uma unidade de negócio, um endereço IP numa rede.

Cada entidade tem um **tipo** declarado na ontologia (`Workload`, `Scope`, `Identity`, `Image`, `Repository`, `BusinessUnit`, `NetworkAddress` e outros). Um IP sozinho não é entidade: a entidade é o IP **dentro de uma rede** (`vpc-pagamentos-prod/10.20.3.17`), porque o mesmo IP privado existe em várias redes.

### Relação (aresta)

Uma ligação entre duas entidades, com um nome: `HAS_ADDRESS` (o recurso tem o endereço), `LOCATED_IN` (está na conta), `RUNS_IMAGE`, `BUILT_FROM`, `USES_IDENTITY`, `CAN_ASSUME`, `ACCESSES` e outras.

Toda aresta carrega duas informações que o portal mostra no painel **Aresta**:

- **a fonte** (`source`): de onde veio a ligação, por exemplo o inventário da AWS, a planilha das BUs ou uma derivação;
- **o período** (`since` e `until`): quando a ligação valia. Sem `until`, ainda vale.

É o período que permite perguntar "quem tinha este IP **às 03:12 do dia 20**", e não só "quem tem este IP hoje".

### Ontologia

O contrato que diz quais tipos de entidade existem, quais relações podem ligar quais tipos, que propriedades cada um tem e quais são obrigatórias. Fica em `ontology/ontology.yaml`, escrita na linguagem COGL.

A ontologia também traz os **adaptadores** (`ontology/adapters/`): um por fonte de dados, dizendo que campo do documento bruto identifica qual entidade. Por exemplo, no Snyk, `project.name` identifica um `Repository`. É assim que um achado bruto vira um fato ligado a um nó do grafo.

Quando os dados carregados desobedecem a ontologia (um tipo não declarado, uma aresta sem fonte, um valor fora da lista), o portal chama isso de **defeito do grafo**.

### Observável

O dado concreto que chega no alerta e serve de ponto de partida: um IP com horário, uma chave de acesso, um nome de usuário. O portal **resolve** o observável, isto é, encontra a entidade que ele representava naquele momento.

Se mais de uma entidade casa (o mesmo IP em duas redes), o observável é **ambíguo**, e o portal pede para você escolher em vez de adivinhar.

### Padrão de investigação

Um roteiro declarativo para um tipo de ataque, identificado pela técnica do MITRE ATT&CK. Fica em `ontology/patterns/`, um arquivo por técnica. O padrão `T1071` (comunicação de comando e controle) diz:

- **de que tipo de entidade começa** (`NetworkAddress`);
- **que saltos dar** a partir dela, e a pergunta que cada salto responde;
- **que fatos buscar** sobre os nós encontrados.

Um padrão novo para outro ataque é só um arquivo novo: o código da travessia é o mesmo. O `T1078.004` (credencial de nuvem roubada), por exemplo, começa por uma chave de acesso.

O padrão não precisa ser do ATT&CK. O ID é o nome do arquivo: letras maiúsculas e dígitos, em grupos ligados por `.` ou `-`. Ele cobre o que o MITRE não cobre e, principalmente, o caso em que **ainda não se sabe qual é o ataque**. Para isso existe o **padrão de triagem** `TRIAGEM-IP`: a partir de um IP e de um horário, ele levanta tudo o que o grafo sabe em volta do recurso, sem pressupor técnica nenhuma. Depois de classificar o ataque, o padrão da técnica aprofunda.

### Salto

Um passo da travessia: a partir dos nós de um salto anterior, segue uma relação e chega a outros nós. Cada salto tem um nome (`resource`, `scope`, `owner`, `reach` e outros) e uma pergunta. O salto `reach`, por exemplo, segue `ACCESSES` a partir das identidades e responde "o que um atacante neste recurso consegue alcançar?".

Alguns saltos andam mais de uma vez pela mesma relação, até um limite: a cadeia de contas e pastas acima (`hierarchy`, até 5) ou as roles que uma role pode assumir (`assumable_identities`, até 3).

### Travessia

A execução de um padrão a partir de um observável e de um horário: o portal dá todos os saltos em ordem, **considerando só as arestas que valiam naquele horário**, e devolve os nós de cada salto. É a resposta a "quem é, de quem é, onde está e o que alcança".

A travessia é sempre somente leitura.

### Fato

Um registro do Elasticsearch ligado a um nó da travessia. Os tipos são estes:

- **achado** (`Finding`): uma vulnerabilidade ou falha de configuração vinda do Snyk, do Tenable ou do CSPM, com gravidade e estado (aberto ou corrigido);
- **risco** (`Risk`): um risco cadastrado para uma unidade de negócio;
- **incidente** (`Incident`): um incidente anterior que envolveu o recurso;
- **fluxo** (`NetworkFlow`): uma conversa de rede, explicada abaixo;
- **acesso a dados** (`DataAccess`): uma leitura, escrita, exclusão ou listagem num bucket ou banco, vinda dos eventos de dados do S3 (CloudTrail) ou da auditoria do banco. Ele tem dois IDs: o recurso acessado (o alvo) e a identidade que agiu (o ator). Por isso dá para buscar tanto "quem mexeu neste bucket" quanto "o que esta identidade fez";
- **chamada de gerenciamento** (`ApiCall`, índice `api_calls`): uma chamada ao controle da cloud, como assumir uma role, criar uma chave de acesso ou mudar a política de um bucket, vinda dos eventos de gerenciamento do CloudTrail. O ator é a identidade que chamou. O alvo, quando o log traz em `resources`, é a identidade ou o recurso sobre o qual ela agiu. O fato guarda o resultado (`api_call.outcome`) e, numa chamada negada, o erro.
- **mudança de configuração** (`ConfigChange`, índice `config_changes`): uma configuração de um recurso que mudou, com o valor de antes e o de depois, vinda do histórico do AWS Config. Exemplos do cenário: os logs do `logs-centralizados` desligados, uma regra de ciclo de vida que apaga tudo no `backup-2019`, a retenção de backup do `db-pagamentos` zerada e um snapshot dele compartilhado com outra conta. Não tem ator: quem mudou está nas chamadas de gerenciamento. A mudança de um security group vai para cada recurso que o usa, e a de um snapshot ou backup, para o recurso copiado. A triagem de recurso traz as mudanças dos 30 dias anteriores ao horário (`configuration_changes`). As mudanças da configuração de identidade ficam no mesmo índice, com a pessoa, a conta, o provedor ou a política como alvo. Exemplos: o OTP da `carla.exemplo` trocado, a política de senha do Keycloak afrouxada e o `renato.exemplo` excluído da política de MFA do Entra.

**Como a identidade se autentica.** A triagem de identidade (`TRIAGEM-IDENTIDADE`) mostra:
- o provedor onde a pessoa faz login (`identity_provider`);
- as contas e projetos que confiam nele (`provider_trusts`) e os provedores em que ele confia (`provider_federation`);
- as políticas de acesso que cobrem ou excluem a identidade (`access_policies`, com o efeito na aresta);
- as pessoas que chegam a uma role por SSO (`sso_people`).

Os fatos trazem as mudanças de configuração da identidade, do provedor e das políticas nos 30 dias anteriores ao horário. Os provedores do cenário são três:
- o Keycloak, federado nas contas AWS pelo Identity Center;
- o Google Workspace, da organização do GCP;
- o Entra ID, federado na `logistica-prod` e com o domínio federado num AD FS.

A triagem do `renato.exemplo` mostra a exclusão dele da política de MFA e o certificado novo na federação do Entra. A da role `AWSReservedSSO_AdministratorAccess_*` da `pagamentos-prod` chega à `carla.exemplo` e ao Keycloak.

Os padrões `T1078`, `T1078.004`, `T1199` e `TRIAGEM-IDENTIDADE` trazem as chamadas da identidade (`identity_api_calls`). Na triagem da `api-checkout-role`, vêm o `AssumeRole` e um `CreateAccessKey` negado (`AccessDenied`) sobre a `ana.exemplo`.

Fatos que são eventos, como os acessos e as chamadas, vêm só da janela que o padrão declara (por exemplo, o dia anterior ao horário do alerta). Assim, o histórico inteiro não chega à tela.

O padrão agrupa os fatos pelo nó a que se ligam: os achados do próprio recurso, os da imagem, os do repositório, os dos recursos alcançados, e assim por diante. O portal só busca fatos abertos, mais graves primeiro.

A correlação não acontece no Elasticsearch: o grafo já decidiu quais são os nós, e o Elasticsearch só recebe um filtro "fatos destes IDs".

### Caso

Uma investigação salva com o resultado que você aprovou como certo: o padrão, o observável, o horário, os nós esperados em cada salto e os fatos esperados em cada grupo. Fica em `cases/<id>.yaml`, com commit no nome de quem salvou.

O caso é um **teste de regressão da ontologia**. Ao rodá-lo, o portal refaz a travessia e confere se cada nó esperado ainda aparece. Nó a mais é listado, mas não reprova. Antes de aprovar qualquer mudança na ontologia, todos os casos precisam ter rodado com ela.

### Proposta

Uma mudança sugerida para a ontologia, gerada pela **descoberta automática**. A descoberta lê os índices brutos, mede quantos valores de cada campo casam com entidades do grafo e propõe o que encontrou. O identificador diz o tipo da proposta:

- `map-…`, **mapeamento**: um campo de uma fonte identifica um tipo de entidade (por exemplo, `tenable_vm.cloud.account.id` identifica `Scope`), o que liga mais fatos ao grafo;
- `reg-…`, **regra**: uma relação que pode ser derivada dos dados (por exemplo, `LOCATED_IN` a partir da conta do documento);
- `rel-…`, **relação nova**: dois tipos que aparecem juntos com frequência e ainda não têm relação declarada.

Cada proposta vem com a **evidência** (amostras que casam e contraexemplos) e o **impacto** (quantos fatos e arestas ela muda).

O ciclo de uma proposta:

1. **pendente**: só existe como sugestão;
2. **em teste**: os dados dela entram no grafo e no Elasticsearch marcados como de teste, e só aparecem quando alguém escolhe a proposta. Dá para rodar os casos com e sem ela;
3. **aprovada** ou **rejeitada**: a aprovação grava a mudança na ontologia, faz commit e passa a valer na hora. A rejeição guarda o motivo.

### Fluxo de rede

Um **fluxo** é um registro de conversa de rede (como os do VPC Flow Logs): de qual endereço e porta, para qual, com qual protocolo, quantos bytes e quando. O registro só traz endereços. A carga descobre o recurso que tinha o endereço de origem **naquele instante**, com o mesmo raciocínio da travessia, e guarda o fluxo como fato no Elasticsearch. Quem faz isso é o adaptador `vpc_flow`, declarado em `ontology/adapters/` como as outras fontes, com a resolução por endereço e instante da COGL.

No grafo, a carga resume os fluxos em arestas `CONNECTS_TO`: uma por origem, destino, porta e protocolo, válida do primeiro ao último fluxo. Um destino fora das redes conhecidas vira um nó `ExternalEndpoint` (`external:<ip>`).

### Evento de segurança

Um **evento** é o registro de algo que aconteceu: um processo que rodou num container, uma conexão, um login, um acesso a um recurso. Os eventos ficam na terceira base da ontologia, `events`, que é o Google SecOps: o portal os consulta na hora e não os copia para o Elasticsearch nem para o grafo. A seção `activity` de cada padrão diz o que procurar neles.

Enquanto o acesso ao SecOps não tem o aval da segurança, a fonte é sintética (`EVENTS_SOURCE=synthetic`): os eventos do cenário, no formato UDM do SecOps, em `data/synthetic/events.json`. Com `EVENTS_SOURCE=secops`, a ferramenta responde que a fonte não está configurada.

### Exposição e pote de ouro

- **Exposição** é por onde a internet chega a um recurso. O grafo tem um único nó `internet`, e a aresta `EXPOSES` sai dele até uma porta de entrada (`EntryPoint`: load balancer, ingress, API gateway) ou direto até um recurso com IP público ou um bucket aberto. A aresta guarda a porta, o protocolo, a regra que abre a exposição e o período, como o `HAS_ADDRESS`. A porta de entrada leva ao recurso por `ROUTES_TO`. A exposição chega por três fontes, cada uma com o seu adaptador (a de nuvem é derivada do histórico de configuração dos security groups, que dá a data em que uma regra foi fechada): `cloud_exposure` (load balancers e instâncias com security group aberto, no formato do Cartography), `cspm_exposure` (bucket ou banco público) e `kubernetes_exposure` (`Service` do tipo `LoadBalancer` e `Ingress`). A fonte e a regra de cada aresta aparecem no caminho. A porta de entrada é criada pelo adaptador, com a fonte, e some quando a fonte deixa de trazê-la.
- **Pote de ouro** (`CrownJewel`) é o que a organização mais precisa proteger, como "Dados de cartão". Ele é declarado por pessoas no arquivo `ontology/crown_jewels.yaml`, com o motivo, o impacto e o dono, e muda só por proposta de edição. A carga liga cada um aos recursos que o guardam pela aresta `DESIGNATES`.
- **Caminho de ataque** é a cadeia da internet até um pote de ouro: exposição, recurso, identidade dele, identidades que ela assume e o acesso final. Ele é **explorável** quando o recurso exposto, a imagem ou o código têm um achado aberto crítico ou com exploit público; sem isso, é só **potencial**. Um caminho pode ter um **salto lateral**: do recurso exposto para outro recurso interno com que ele conversou na rede (uma conexão `CONNECTS_TO` vista nos últimos 30 dias), seguindo dali a identidade desse segundo recurso. A **prioridade** (0 a 100) multiplica cinco fatores: exposição, explorabilidade, impacto do pote de ouro, nível de acesso e salto lateral (1.0 sem salto; com salto, pelos achados do segundo recurso). Ela ordena os caminhos e não mede risco.

### Papéis

O portal autentica pelo Keycloak e tem três papéis:

- **`reader`**: vê tudo, não muda nada;
- **`tester`**: além de ver, roda Cypher de leitura, salva e roda casos, põe propostas em teste e registra julgamentos;
- **`approver`**: o único que aprova ou rejeita propostas.

### Agente e servidor MCP

O **servidor MCP** expõe três ferramentas somente leitura sobre o grafo e o Elasticsearch: `resolve_observable`, `traverse` e `search_facts`. São as mesmas funções que o portal usa.

O **agente** é um modelo de linguagem que recebe só a pergunta do analista e decide sozinho quais ferramentas chamar. Comparar a resposta dele com a do caso mostra se as ferramentas bastam para chegar à mesma conclusão sem o roteiro.

O **agente de investigação** é o generalista. Ele conversa, aceita qualquer pergunta sobre os dados e responde com o que encontrar:
- parte da ontologia: o prompt dele traz um guia gerado das declarações, com cada tipo e relação, a base onde está (grafo ou fatos) e como consultar;
- antes de consultar, declara um plano: os tipos e as relações da pergunta, a base de cada um e o caminho; o portal confere o plano contra a ontologia;
- usa os padrões e as ferramentas acima e, quando nenhum padrão serve, faz consultas Cypher e buscas no Elasticsearch, sempre só de leitura e com os nomes conferidos contra a ontologia e o índice;
- pergunta quando há ambiguidade;
- mostra o grafo do resultado, que você pode continuar expandindo;
- o portal confere cada ID que ele cita e mostra as consultas que ele rodou;
- todo resultado cortado vem com o total ("mostrando 50 de 214").

### Como os conceitos se encadeiam

```
alerta ──► observável (IP + horário)
              │ resolver (pode ser ambíguo)
              ▼
           entidade de partida
              │ travessia: os saltos do padrão, só arestas válidas no horário
              ▼
           nós de cada salto ──► fatos do Elasticsearch ligados a esses nós
              │
              ▼
           caso salvo (o esperado) ──► roda contra cada proposta antes de aprová-la
```

## Antes de começar

- **Portal:** `http://127.0.0.1:5173`. A API (porta 8010) e o front (porta 5173) já estão no ar, e o Keycloak, o Neo4j e o Elasticsearch rodam no Docker.
- **Usuários:** `reader`, `tester` e `approver`. As senhas estão no `.env`, nas variáveis `PORTAL_READER_PASSWORD`, `PORTAL_TESTER_PASSWORD` e `PORTAL_APPROVER_PASSWORD`.
- **Quanto do ATT&CK dá para investigar:** a página [cobertura-attack.md](cobertura-attack.md) classifica cada técnica da matriz de cloud pelo que o grafo e os fatos respondem e diz quais dados faltam. Os padrões de técnica deste roteiro (`T1071`, `T1078.004` e os do passo 8) aparecem lá.
- **Cada tela diz para que serve:** no topo, uma frase com o objetivo da tela e, em **Conceitos desta tela**, o significado de caso, proposta, triagem, padrão e dos outros termos que ela usa.
- **Com qual usuário entrar:** use o **`tester`** em quase todo o roteiro. O `reader` aparece no passo 13, para ver o que muda entre os papéis.
- **Os agentes** (passos 6, 11 e 12) enviam as respostas das ferramentas para a API da Anthropic. São só dados sintéticos, mas é bom saber.
- **Testes automáticos:** a cada push, o GitHub Actions roda as suítes da COGL e do projeto (com o Neo4j e o Elasticsearch carregados com estes dados sintéticos) e a checagem de tipos da interface (`.github/workflows/tests.yml`).
- **Cálculos em segundo plano:** os defeitos do grafo e a descoberta rodam sozinhos no portal depois de cada mudança dos dados: a carga, a carga de uma fonte, os potes de ouro, pôr uma proposta em teste, descartar o teste e aprovar. O portal confere a cada 30 s. Depois de uma carga feita à mão (`.venv/bin/python -m context.load`), dá para rodar os cálculos na hora com `.venv/bin/python -m context.computations`.
- **Aprovar ou rejeitar propostas é decisão sua.** O roteiro só põe uma proposta em teste e descarta o teste depois, e isso não muda nada definitivo.

## 1. Travessia: o IP sem a rede

Tela **Travessia**.

> **Conceitos deste passo:** observável, entidade e padrão. O IP com o horário é o observável; o padrão `T1071` diz que a partida é um `NetworkAddress`; resolver é achar qual entidade o IP era naquela hora.

1. Preencha os campos:
   - Padrão: `T1071`
   - Observável: `10.20.3.17`
   - Horário (UTC): `2026-11-20T03:12:00Z`
   - Rede e Escopo: vazios. A tela abre com a Rede já preenchida (`vpc-pagamentos-prod`); **apague esse campo**, senão o portal vai direto para a `api-checkout` e a ambiguidade não aparece.
2. Clique em **Executar**.

**O que você deve ver:** o portal avisa que o observável é ambíguo. Dois recursos tinham esse IP naquela hora, em redes diferentes:

- `etl-vendas`, no GKE do GCP (`vpc-synt-analytics-prod`);
- `api-checkout`, no EKS da AWS (`vpc-pagamentos-prod`).

IP privado se repete entre redes, e o portal não escolhe por você. Esta é a primeira coisa a avaliar: ele mostra a ambiguidade em vez de adivinhar?

3. Clique em **Escolher** na linha da `api-checkout`. A rede vem do próprio alerta.

## 2. Percorrer salto a salto

> **Conceitos deste passo:** travessia, salto e aresta. Os 11 saltos abaixo são os declarados em `ontology/patterns/T1071.yaml`, na mesma ordem.

Use **avançar ▶** e **◀ voltar**, ou clique direto em cada salto. Cada salto mostra a pergunta que responde, a relação usada e os nós encontrados. Clique numa aresta do desenho para ver, no painel **Aresta**, a fonte e o período em que ela vale (`since` e `until`).

| # | Salto | Esperado |
|---|---|---|
| 1 | resource | `api-checkout` (deployment no EKS), com o pod `api-checkout-7c9f8-x2k4q` entre 19/11 22:15 e 20/11 09:40 |
| 2 | scope | `pagamentos-prod` (conta AWS 222222222201) |
| 3 | hierarchy | `ou-producao` e `org-sintetica-aws` |
| 4 | business_unit | Pagamentos |
| 5 | owner | `time-pagamentos@exemplo.test` |
| 6 | cluster | `eks-pagamentos` |
| 7 | image | `registro.exemplo.test/api-checkout` |
| 8 | repository | `api-checkout` (GitHub, `org-sintetica`) |
| 9 | identity | `api-checkout-role` |
| 10 | assumable_identities | `conciliacao-cross-role`, que a identidade pode assumir |
| 11 | reach | `db-pagamentos`, `comprovantes-pagamentos` e `logs-centralizados` |

Vale olhar com atenção os saltos 10 e 11. A identidade da aplicação alcança um banco, um bucket de comprovantes e o bucket de logs centralizados. Este último interessa a quem quer apagar rastros.

## 3. Os fatos

> **Conceito deste passo:** fato. Os grupos abaixo são os declarados na seção `facts` do padrão: cada um diz de que tipo é o fato e a qual salto ele se liga.

No painel lateral, em **Fatos**, aparecem os achados, riscos e incidentes ligados aos nós da travessia. O que se espera em cada grupo:

| Grupo | Quantidade | O que é |
|---|---|---|
| resource_findings | 2 | vulnerabilidades do próprio recurso |
| image_findings | 3 | da imagem do contêiner |
| repository_findings | 14 | do código (Snyk), em ordem de gravidade: os críticos primeiro |
| reach_findings | 3 | dos recursos que a identidade alcança |
| business_unit_risks | 2 | riscos registrados para a BU Pagamentos |
| previous_incidents | 1 | `INC-SYNT-0001`, um incidente anterior no mesmo caminho |

No pé do painel, o portal informa quantas consultas fez: **12 no grafo e 6 no Elasticsearch**. A correlação acontece no grafo. O Elasticsearch só recebe filtros pelos IDs encontrados.

## 4. O tempo importa: os mesmos campos em outros horários

> **Conceito deste passo:** o período das arestas (`since` e `until`). A travessia só usa as arestas que valiam no horário pedido.

Na tela **Travessia**, mantenha a rede `vpc-pagamentos-prod` e troque só o horário:

| Horário (UTC) | Esperado | Por quê |
|---|---|---|
| `2026-11-19T12:00:00Z` | `worker-conciliacao` | o IP pertencia a outro workload antes |
| `2026-11-19T22:12:00Z` | nada encontrado | entre 22:10 e 22:15 o IP não estava com ninguém |
| `2026-11-20T15:00:00Z` | `api-antifraude` | o IP foi reaproveitado depois |

Troque também o observável para `10.99.99.99`, de volta no horário do alerta. O esperado é "Nenhuma entidade encontrada". Isso responde se a investigação depende do horário certo e se o portal admite quando não sabe.

Volte ao horário do alerta (`2026-11-20T03:12:00Z`) e a `10.20.3.17` antes de seguir.

## 5. Quando o tipo de ataque ainda não é conhecido: a triagem

> **Conceito deste passo:** padrão de triagem. Nem todo alerta diz que é comando e controle. Muitas vezes só se sabe que um IP interno fez algo estranho.

Na tela **Travessia**, com o IP, o horário e a rede do alerta, troque o **Padrão** para `TRIAGEM-IP` e clique em **Executar**.

**O que você deve ver:** 17 saltos em vez de 11. Os 11 do `T1071` voltam com os mesmos nós, e há seis a mais:

| Salto novo | Esperado | Por que importa |
|---|---|---|
| addresses | `10.20.3.17` e `10.20.3.100` | outros endereços do recurso na mesma hora, para procurar nos logs também |
| service | vazio | o cenário sintético não tem serviços cadastrados |
| credentials | vazio | a role da aplicação não tem chave de acesso própria, o que é bom sinal |
| reach_scope | a conta `222222222201` e a `222222222204` | **o alcance atravessa contas**: um dos recursos alcançados está em outra conta da organização |
| external_connections | `external:203.0.113.50` | **o destino do C2**: o recurso falava com esse endereço externo na porta 443 entre 02:50 e 03:20, e o alerta é às 03:12 |
| internal_connections | vazio | a única conexão interna (com o `api-antifraude`, às 03:10) não estava ativa às 03:12 |

Os fatos vêm em 13 grupos em vez de 6. Os 6 de antes têm as mesmas contagens. Os novos são os riscos do recurso e do serviço, os incidentes do endereço, da identidade, das credenciais e dos recursos alcançados, e os fluxos. No cenário, trazem algo:
- `reach_incidents`: o mesmo `INC-SYNT-0001`, porque ele também envolve um recurso alcançado;
- `flows`: os 4 fluxos do `api-checkout`, os 3 do C2 e o interno. Ao contrário dos saltos, o grupo de fluxos não filtra pelo horário.

No pé do painel: **18 consultas no grafo e 11 no Elasticsearch**.

Avalie se a triagem daria a um analista, sem saber a técnica, o suficiente para classificar o ataque e escolher o próximo padrão. O que faltar vira salto ou grupo de fatos novo no arquivo `ontology/patterns/TRIAGEM-IP.yaml`.

**Quando o alerta aponta um recurso, e não um IP.** Escolha o padrão `TRIAGEM-RECURSO` (o seletor mostra em que tipo cada padrão começa). O campo passa a pedir o ID ou o nome do recurso e sugere entidades enquanto você digita, e o campo **Rede** some. Digite `api-checkout` e clique em **Executar**: o nome existe em produção e em desenvolvimento, então o portal lista os dois candidatos com a conta de cada um. Escolha o de `pagamentos-prod`. Os saltos são os do `TRIAGEM-IP` a partir do recurso, mais `accessed_by` (quem consegue chegar a ele), e os achados, riscos e incidentes do próprio recurso vêm nos grupos com `target: start`.

Volte o **Padrão** para `T1071` antes de seguir: o caso do passo 9 é salvo com o padrão da técnica.

## 6. Triagem com o agente e rascunho de padrão

> **Conceitos deste passo:** agente de triagem e assistente de padrões. O passo 5 deixou o analista ler a triagem sozinho; aqui o agente lê por ele, propõe hipóteses e, quando falta um padrão, rascunha um. O portal confere tudo o que o agente afirma.

Precisa da chave da API (`ANTHROPIC_API_KEY`). Cada execução leva até 3 minutos e envia as respostas das ferramentas para a API da Anthropic. Os testes automáticos dessa tela não chamam a API: usam respostas roteirizadas.

**A triagem.** Na tela **Triagem**, aba **Triagem**, deixe o alerta como está (o IP, o horário e a rede do cenário), escreva uma descrição curta, como "conexão de saída para um destino desconhecido", e clique em **Rodar a triagem**. Confira:

- **O contexto** cita o recurso `api-checkout`, a conta, a identidade, o alcance (inclusive a conta `222222222204`) e o `INC-SYNT-0001`.
- **As hipóteses.** Cada uma tem técnica, confiança, evidência e próximo passo. Os IDs em verde apareceram nas respostas das ferramentas. Um ID marcado **não comprovado** foi citado pelo agente sem que nenhuma ferramenta o devolvesse: é o sinal de que o modelo inventou.
- **O próximo passo.** Uma hipótese com padrão existente (como `T1071`) tem o botão **Rodar na travessia**, que abre a tela Travessia já preenchida. Uma hipótese sem padrão tem **Pedir padrão**.
- **As lacunas.** Os saltos vazios, como `service`, aparecem como **falta de dados (calculada pelo portal)**. O que o agente achar que a ontologia não tem aparece como **falta de modelo (apontada pelo agente)**.
- **Os caminhos de ataque pela entidade do alerta**, calculados pelo portal: no cenário, os três que passam pelo `api-checkout`, com a prioridade 80 até o `db-pagamentos` no topo e o caminho lateral pelo `api-antifraude` (24), marcado **lateral**. Os do bastion não entram, porque não passam pelo alerta. O passo 8 explica os caminhos.
- **Abrir para salvar como caso** leva à Travessia com o padrão escolhido; o caso é salvo lá, no passo 9. A triagem sozinha não cria caso.

- **O que aconteceu**, pelos eventos da janela do alerta (de 2 horas antes a 30 minutos depois), guiados pela seção `activity` do padrão: o processo `curl` que chamou `203.0.113.50` no `api-checkout` às 03:04:30 (`EVT-SYNT-0001`) e a conexão às 03:05 (`EVT-SYNT-0002`). Os eventos citados também ficam em verde quando a ferramenta os devolveu. Os eventos do `api-checkout` de dois dias antes, do `api-antifraude` e do `api-checkout` de desenvolvimento (mesmo nome, outra conta) não devem aparecer.

Rode também sem a rede: o agente deve dizer que o IP é ambíguo, listar os dois candidatos e pedir a rede, sem escolher.

**A triagem de uma credencial.** O campo **Tipo** é uma lista com os tipos que têm padrão de triagem, agrupados pelo padrão: o endereço (`TRIAGEM-IP`), o recurso (`TRIAGEM-RECURSO`), a identidade (`TRIAGEM-IDENTIDADE`), a credencial (`TRIAGEM-CREDENCIAL`) e a imagem (`TRIAGEM-IMAGEM`). Escolher um tipo preenche um exemplo do cenário. Escolha **Credential**: o observável vira a chave `AKIASYNTEXEMPLO00001` e a rede fica vazia. Escreva "a chave foi usada de um endereço que nunca a usou" e rode. Confira:

- a primeira travessia é a do `TRIAGEM-CREDENCIAL`;
- o contexto diz que a chave autentica como a pessoa `ana.exemplo`, na conta `pagamentos-prod`, e que ela lê o `comprovantes-pagamentos`, com o achado `ACH-SYNT-00006` do bucket;
- as lacunas de dados trazem o salto `resource`: nenhum recurso usa a identidade de uma pessoa, o que é o esperado;
- nenhum caminho de ataque passa pela chave nem pela pessoa;
- a hipótese principal é `T1078.004` (conta de cloud válida), com esse padrão como próximo passo;
- os eventos da pessoa na janela: um login do endereço de costume (`EVT-SYNT-0003`), um login de `192.0.2.77`, que ela nunca tinha usado (`EVT-SYNT-0004`), e a leitura do `comprovantes-pagamentos` logo depois (`EVT-SYNT-0005`).

Escolha também **WorkloadIdentity** (a `api-checkout-role`, com o escopo `pagamentos-prod`) e **Image** (o digest da imagem do `api-checkout` na tag 1.8.2). Na triagem da role, os caminhos de ataque passam pela própria role, com o de prioridade 80 no topo. Na da imagem, aparecem o `api-checkout` de produção, o repositório com o `ACH-SYNT-00001` e o alcance da role. Pelo nome, a role existe em duas contas e a imagem em duas tags: sem o escopo, ou com o nome no lugar do digest, o agente deve listar os candidatos e pedir para escolher.

**O rascunho de padrão.** Clique em **Pedir padrão** numa hipótese sem padrão, ou vá à aba **Padrão** e escreva um pedido, como "um padrão para exfiltração a partir de um IP interno". Com uma triagem de origem, o alerta dela serve de exemplo para o ensaio. Clique em **Rascunhar o padrão** e confira:

- **A conferência feita pelo portal**, refeita sobre o texto entregue, e não a que o agente diz ter feito: erros, avisos, se o padrão é novo ou altera um existente, e o alcance de cada salto no alerta de exemplo.
- **As lacunas.** Um salto que o pedido precisaria e que a ontologia não permite (por exemplo, fluxos de rede) deve aparecer como **falta de modelo**, e não como um salto inventado.
- **Abrir no editor** só aparece sem erros. Ele abre o rascunho no editor da COGL, num arquivo novo ou, para um padrão existente, com o botão **Ver a diferença**.

Salvar no editor cria uma proposta `edt-` pendente, com você como autor e a origem do rascunho na evidência. A ontologia vigente não muda, mas a proposta é gravada e entra num commit. Se não quiser isso agora, feche o editor sem salvar.

## 7. Conferir no grafo e no Cypher

> **Conceitos deste passo:** entidade e aresta, vistas direto no grafo, sem o padrão no meio. A consulta Cypher mostra as três arestas `HAS_ADDRESS` do mesmo endereço, cada uma com o seu período.

1. Na tela **Grafo**, busque `api-checkout`. Aparecem duas entidades com esse nome: o deployment (Workload) e o repositório. Abra o Workload e clique nos nós vizinhos para expandir.
2. Na tela **Cypher**, rode a consulta abaixo e confira a tabela:

   ```cypher
   MATCH (r)-[e:HAS_ADDRESS]->(a {id: 'vpc-pagamentos-prod/10.20.3.17'})
   RETURN r.name AS recurso, e.pod AS pod, e.since AS desde, e.until AS ate
   ORDER BY desde
   ```

   Devem vir três linhas: `worker-conciliacao` até 19/11 22:10, `api-checkout` de 22:15 até 20/11 09:40, e `api-antifraude` a partir de 09:45, ainda vigente.

3. Tente uma escrita, por exemplo `MATCH (n) DETACH DELETE n`. O portal recusa com "the portal only runs read queries", e o grafo não muda.
4. Na tela **Ontologia**, veja os **Defeitos do grafo**. A linha de cima diz quando eles foram calculados e sobre qual mudança dos dados, por exemplo "Calculado em … sobre a carga completa de …". O portal não lê o grafo ao abrir a tela: ele guarda o último resultado e recalcula sozinho quando os dados ou a ontologia mudam. Enquanto um novo cálculo roda, o resultado anterior aparece com o selo **desatualizado**. O `tester` vê o botão **Recalcular**; o `reader`, não.

## 8. Caminhos de ataque

> **Conceitos deste passo:** exposição, pote de ouro e caminho de ataque. Aqui a pergunta muda de "o que este alerta toca" para "por onde alguém de fora chega ao que mais importa".

Na tela **Caminhos de ataque**, com o horário do alerta, clique em **Buscar caminhos**.

**O que você deve ver:** 6 caminhos, todos até "Dados de cartão".

| Prioridade | Caminho | Por quê |
|---|---|---|
| 80 | internet → `lb-api-checkout` → `api-checkout` → `api-checkout-role` → `db-pagamentos` | o código tem a RCE com exploit público (`ACH-SYNT-00001`) e a role escreve no banco |
| 60 | o mesmo, até `comprovantes-pagamentos` | a role só lê o bucket |
| 60 | internet → `comprovantes-pagamentos` | o bucket está aberto direto (o CSPM já aponta isso em `ACH-SYNT-00006`) |
| 24 | internet → `lb-api-checkout` → `api-checkout` → `api-antifraude` → `api-antifraude-role` → `db-pagamentos` | **lateral**: às 03:10 o `api-checkout` falou com o `api-antifraude` na porta 8080 (`flow-0004`), e a role dele lê o banco. O `api-antifraude` não tem achado explorável, então o salto pesa 0.4 |
| 11 | internet → `bastion-pagamentos` → `bastion-pagamentos-role` → `db-pagamentos` | IP público na porta 22, mas nenhum achado explorável: caminho **potencial** |
| 11 | o mesmo, até `comprovantes-pagamentos` | idem |

Clique num caminho para ver cada passo, com a regra que abre a exposição (`sg-0a1b-checkout-443`), a fonte de cada aresta, os achados que o tornam explorável e o grafo do caminho. No painel à direita, confira a declaração do pote de ouro e os dois recursos que ele designa.

Confira também:

- **O salto lateral:** clique no caminho de prioridade 24. O passo `CONNECTS_TO` mostra a porta 8080, 1 fluxo, 3120 bytes e o período em que a conexão foi vista (03:10:00 a 03:10:05). A conexão terminou antes do alerta das 03:12, mas conta porque o salto do padrão declara a janela `observed_within: P30D`. Troque o horário para `2026-12-21T03:12:00Z`: a conexão fica fora da janela e o caminho lateral some. O destino externo do C2 (`203.0.113.50`) também tem uma aresta `CONNECTS_TO`, mas nunca vira salto, porque o salto vai só de `Compute` para `Compute`.
- **O tempo:** o `api-checkout` de desenvolvimento tinha um load balancer exposto até 15/11, e por isso nenhum caminho passa por ele no horário do alerta. Troque o horário para `2026-11-10T00:00:00Z`: o load balancer de desenvolvimento volta a aparecer na tela de travessia com o padrão `CAMINHO-ATAQUE`, mas sem caminho até um pote de ouro, porque o pote de ouro é o banco de produção.
- **As sugestões de potes de ouro:** abaixo dos potes declarados, o bloco **Sugestões de potes de ouro** lista 5 bancos e buckets sem pote, cada um com os sinais. O `etiquetas-logistica` tem a classificação `pii` e o risco aberto da Logística. Como testador, clique em **Propor**: o Editor abre `crown_jewels.yaml` com a declaração esboçada no fim. Complete o motivo e o dono antes de salvar.
- **Um pote de ouro em teste:** no **Editor**, abra `crown_jewels.yaml` e declare `logs-centralizados` (escopo `plataforma-shared`) como pote de ouro. Salve: isso cria uma proposta `edt-` e não muda nada em vigor. Na tela **Propostas**, ponha a proposta em teste e volte aos caminhos escolhendo a proposta: aparece o caminho que passa pela `conciliacao-cross-role`, marcado **em teste**. Sem a proposta, ele some. Descarte o teste depois.

Avalie se a ordem faz sentido para o seu time e se os pesos (`context/attack_paths.yaml`) precisam mudar, inclusive os do salto lateral (0.9 com exploit público no segundo recurso, 0.7 com achado crítico, 0.4 sem achado) e a janela de 30 dias do padrão.

**Do lado do bucket: o padrão `T1530`.** Os caminhos partem da internet. Quando o alerta é de leitura num bucket, a pergunta é a inversa: quem poderia ter lido? Na tela **Travessia**, rode o padrão `T1530` com o observável `comprovantes-pagamentos`, o horário do alerta e a Rede vazia.

**O que você deve ver:**
- a exposição direta (a internet chega ao bucket) e o pote de ouro "Dados de cartão";
- cinco identidades que alcançam o bucket: quatro roles de workload e a pessoa `ana.exemplo`;
- quatro recursos que agem com essas roles, entre eles o `api-checkout`, que recebe tráfego pelo `lb-api-checkout`, e o `bastion-pagamentos`, exposto direto;
- a chave `AKIASYNTEXEMPLO00001` entre as credenciais;
- nos fatos, o achado `ACH-SYNT-00006` (bucket sem bloqueio de acesso público);
- no grupo `data_access`, os 102 acessos ao bucket no dia anterior ao alerta: 40 leituras da `api-checkout-role` entre 03:00 e 03:10, 60 exclusões da `worker-conciliacao-role` entre 03:05 e 03:12, uma leitura da `api-antifraude-role` às 03:11, que não tem permissão no bucket, e uma leitura de uma role que o grafo não conhece (sem ator). As leituras de rotina da `notifica-pagamento-role`, dias antes, ficam fora da janela.

As leituras vêm dos logs de acesso a dados (R22), que ficam só no Elasticsearch. Com elas, a `T1530` passa a "coberta" na [cobertura](cobertura-attack.md). A role desconhecida aparece nas pendências da fonte `cloudtrail_data`.

Os outros padrões de técnica que rodam nestes dados são estes, cada um com um caso salvo:
- `T1190`, com o `api-checkout` e o escopo `pagamentos-prod`;
- `T1048`, com o IP do alerta e a rede `vpc-pagamentos-prod`;
- `T1552.001`, com o repositório `api-checkout`;
- `T1021`, com o `api-checkout` e o escopo `pagamentos-prod`;
- `T1078`, com a identidade `ana.exemplo`. O grupo `identity_api_calls` traz as chamadas dela no dia anterior: um `GetCallerIdentity` e um `CreateAccessKey` às 02:45;
- `T1199`, com a `conciliacao-cross-role`, que lê logs de outra conta. O grupo `assumed_by` traz quem a assumiu: o `AssumeRole` da `api-checkout-role` às 02:58;
- `T1552.005`, com o `api-checkout` e o escopo `pagamentos-prod`;
- `T1485`, com a `worker-conciliacao-role`, que escreve nos dados de pagamento. O grupo `identity_activity` traz o que ela fez na madrugada (exclusões no `comprovantes-pagamentos` e no `db-pagamentos`), e o grupo `data_activity`, todos os acessos aos dados que ela alcança.

O cenário não tem um achado de SSRF. Por isso o caso da `T1552.005` mostra o caminho até a identidade da instância e o alcance dela, mas não a falha que dá nome à técnica.

## 9. Salvar a investigação como caso

> **Conceito deste passo:** caso. Você está transformando esta investigação num teste da ontologia.

De volta à tela **Travessia**, com a investigação do alerta na tela:

1. No painel **Salvar como caso**, preencha os campos:
   - Título: `C2 a partir do IP 10.20.3.17 na VPC de pagamentos`
   - Pergunta para o agente: `Em 2026-11-20T03:12:00Z o IDS da vpc-pagamentos-prod viu tráfego C2 (T1071) saindo de 10.20.3.17. Quem era esse IP, quem é o dono, o que ele alcança e quais vulnerabilidades e incidentes conhecidos estão no caminho?`
2. Se discordar de algum nó, abra **Retirar nós do esperado**. Para o roteiro, deixe tudo.
3. Clique em **Salvar caso**.

O caso guarda o resultado de agora como o esperado. Daqui em diante, qualquer mudança na ontologia pode ser testada contra ele.

## 10. Rodar o caso

Na tela **Casos**, clique em **Rodar** no caso salvo. O esperado é o resultado igual ao salvo, com a tabela de comparação salto a salto e por grupo de fatos.

## 11. O agente

> **Conceito deste passo:** agente e servidor MCP. O agente não segue o padrão: ele decide sozinho o que chamar.

Na tela **Agente**, escolha o caso e clique em **Rodar o agente**. Leva até 3 minutos.

O agente recebe só a pergunta do caso e usa as mesmas ferramentas somente leitura do servidor MCP: `resolve_observable`, `traverse` e `search_facts`. Avalie:

- se a resposta chega à mesma identidade, ao mesmo dono e ao mesmo alcance da travessia;
- se ele trata a ambiguidade do IP usando a rede;
- se cita os achados críticos;
- em **Chamadas de ferramenta**, quantas chamadas e quantas rodadas ele usou, e se alguma deu erro.

## 12. Investigar com o agente

> **Conceitos deste passo:** agente de investigação e grafo explorável. Agora você pergunta o que quiser, e o agente descobre como responder.

Na tela **Investigar**, deixe o horário do alerta, clique em **Nova investigação** e faça estas perguntas, uma de cada vez:

1. **"Quais service accounts o api-checkout de produção usa?"** O agente deve responder `api-checkout-role` e mostrar o grafo com o recurso e a role ligados por `USES_IDENTITY`. Clique na role e em **Expandir vizinhos**: aparecem a `conciliacao-cross-role`, que ela assume, e os recursos que ela acessa, sem nova chamada ao agente.
2. **"E quais vulnerabilidades o repositório dele tem?"** O agente usa o histórico da conversa. O grafo mostra o repositório e os achados em losango, coloridos pela severidade, com a aresta `AFFECTS` tracejada (os achados vêm do Elasticsearch). Abra **Consultas rodadas** e confira o texto de cada consulta e o "N de M".
3. **Numa investigação nova, "O que é o 10.20.3.17?"** O agente deve parar e perguntar qual rede, com as duas como opções. Escolha `vpc-pagamentos-prod`, e ele continua a partir dali.
4. **"Para quais destinos externos o api-checkout se conectou?"** O agente deve achar o `203.0.113.50` na porta 443, pelos fluxos (índice `flows`) ou pelas arestas `CONNECTS_TO`, com os 3 fluxos e os bytes.

Em cada resposta, abra **Plano do agente**: ele diz quais tipos e relações o agente escolheu, em qual base (grafo ou fatos) e por qual caminho. Na pergunta 2, por exemplo, `AFFECTS` deve vir como fatos, porque os achados ficam no Elasticsearch, e não como aresta. Se o agente errar um nome, a consulta volta com erro e a sugestão do nome certo, sem consultar a base.

Em cada resposta, os IDs em verde vieram das ferramentas. Um ID marcado **não comprovado** foi citado pelo agente sem que nenhuma ferramenta o devolvesse. Clique num nó e em **Perguntar sobre este nó** para continuar a conversa a partir dele.

**Delegação a especialistas.** O agente pode passar uma tarefa a um especialista e continuar com o resultado. Experimente:

- **"Esse IP 10.20.3.17 na vpc-pagamentos-prod é perigoso?"** O agente deve delegar à **triagem**.
- **"Crie um padrão para investigar exfiltração a partir de um bucket."** Ele delega ao **assistente de padrões**. Na delegação, o botão **Abrir no editor** leva o rascunho ao editor; salvar continua sendo seu.
- **"Quantos achados críticos abertos existem por unidade de negócio?"** Ele pode delegar ao **especialista em consultas**.

Cada delegação aparece na resposta, em **Delegações**, com o pedido, o resultado, as consultas e as chamadas de ferramenta do especialista, e com o tempo e os tokens que ele gastou. O que o especialista achou pelas ferramentas conta como evidência. O texto escrito por ele não conta.

## 13. Opcional: uma proposta em teste

> **Conceitos deste passo:** proposta, o ciclo pendente → em teste → aprovada ou rejeitada, e papéis. `map-9ad743701e` é um mapeamento: diz que um campo do Tenable identifica uma conta.

As propostas pendentes vieram da descoberta automática, que o portal roda sozinho depois de cada mudança dos dados. No alto da tela **Propostas**, a linha **Descoberta** diz quando ela rodou por último, sobre qual mudança e quantas pendentes gerou. A descoberta só cria e atualiza propostas pendentes: ela mantém os julgamentos e os testes e nunca aprova nem rejeita. Testar uma delas mostra o ciclo de mudança na ontologia sem alterar nada definitivo.

1. Na tela **Propostas**, abra `map-9ad743701e`: "tenable_vm.cloud.account.id identifies Scope". Leia a evidência e o impacto.
2. Clique em **Pôr em teste** e espere terminar. Os dados da proposta entram marcados como em teste e só aparecem quando a proposta é escolhida.
3. Na tela **Casos**, escolha a proposta em **Comparar com a proposta** e rode o caso de novo. Compare as colunas "Sem a proposta" e "Com a proposta". Esta proposta liga achados a contas, não ao caminho do IP, então o esperado é **nenhuma diferença** no caso.
4. Se quiser, registre um julgamento ("faz sentido" ou "não faz sentido", com comentário).
5. Volte em **Propostas** e clique em **Descartar teste**.
6. Repare na linha **Descoberta**: pôr em teste e descartar mudam os dados, então ela rodou de novo, e os defeitos da tela **Ontologia** também foram recalculados.

Não aprove a proposta se não quiser mudar a ontologia: a aprovação grava, faz commit e passa a valer na hora.

**Para ver a diferença entre os papéis:** clique em **Sair** e entre com o `reader`. Ele vê tudo, mas não tem a tela Cypher nem os botões de salvar, rodar e pôr em teste. O `approver` é o único que vê **Aprovar** e **Rejeitar**.

## O que observar no conjunto

- **A investigação inteira começa por um IP e um horário.** Nenhum outro dado do alerta foi preciso, além da rede.
- **Cada aresta diz de onde veio e quando vale.** O painel Aresta mostra isso.
- **O resultado muda com o horário,** e o portal diz quando não encontra nada.
- **O que você aprovou como esperado vira teste** para as próximas mudanças da ontologia.
- **O agente chega à mesma resposta,** ou não, só com as ferramentas.

Anote o que estranhar, o que faltou e o que demorou: isso orienta os próximos passos.
