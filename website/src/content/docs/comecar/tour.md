---
title: Tour pelo portal
description: As telas do portal, uma a uma, com o que cada uma mostra e para que serve.
---

O portal é onde as pessoas investigam, conferem a ontologia e decidem as mudanças. Ele lê o Neo4j e o Elasticsearch, entra pelo Keycloak e tem três papéis:

- **leitor:** vê tudo;
- **testador:** também roda consultas, salva casos e põe propostas em teste;
- **aprovador:** também aprova e rejeita propostas.

Todas as capturas abaixo usam o cenário sintético do projeto: a empresa fictícia de pagamentos com o `api-checkout`, o IP `10.20.3.17` e o alerta das 03:12 de 20/11/2026.

:::tip[Como abrir o portal na sua máquina]
Siga os [primeiros passos](../primeiros-passos/). O portal fica em `http://127.0.0.1:5173` (ou `:8010` com o build pronto). A documentação completa de cada tela está em [Portal](../../projeto/portal/).
:::

Toda tela abre com uma frase do que ela serve, e "Conceitos desta tela" explica os termos que ela usa.

## Grafo: ver como as coisas se ligam

![Tela Grafo: busca por api-checkout, nove entidades com esse nome e a vizinhança do Workload de produção desenhada como grafo](../../../assets/screens/graph.png)

A porta de entrada mais simples. Você busca uma entidade pelo ID ou pelo nome, e o portal lista tudo que bate. Aqui são 9 entidades chamadas `api-checkout`: dois Workloads (produção e dev), o repositório, as identidades, os load balancers e as imagens. É o problema que o projeto resolve: o mesmo nome em lugares diferentes.

Escolhido o Workload de produção, o grafo mostra os vizinhos ("Mostrando 19 de 19"): o cluster onde roda, a role que usa, a imagem, os endereços, o dono. Clicar num nó expande os vizinhos dele. Clicar numa aresta mostra a fonte, a vigência, a regra que a criou e a proposta, se houver.

O filtro "Proposta em teste" mostra como o grafo ficaria se uma proposta fosse aprovada: as arestas dela aparecem tracejadas.

![Tela Grafo: acessos observados do bucket comprovantes-pagamentos na janela de 1 dia até 03:12, com 2 pares com permissão, 1 sem permissão no grafo em vermelho e 3 permissões sem uso tracejadas](../../../assets/screens/graph-observed-access.png)

Num bucket, num banco ou numa identidade, o bloco **Acessos observados** traz do log quem de fato acessou, ao lado da permissão do grafo. No bucket de comprovantes, na janela de 1 dia que termina às 03:12 do alerta, a `api-checkout-role` leu 40 objetos e a `worker-conciliacao-role` apagou 60, as duas com permissão. A `api-antifraude-role` leu um objeto sem ter permissão no grafo, e a aresta dela aparece em vermelho. As permissões que ninguém usou na janela, como a da `ana.exemplo`, ficam tracejadas e esmaecidas. Nada disso vai para o grafo: são arestas só da tela.

## Travessia: um padrão, salto a salto

![Tela Travessia: o padrão T1071 rodado a partir do IP 10.20.3.17, com onze saltos, o grafo percorrido e os fatos à direita](../../../assets/screens/traversal-reach.png)

Aqui um **padrão de investigação** escrito em COGL é rodado a partir do observável de um alerta. No exemplo, o T1071 (comunicação por protocolo de aplicação) começa no IP `10.20.3.17`, num horário e numa rede.

Cada botão é um salto do padrão, com quantos nós ele achou: qual recurso tinha o IP, em que escopo, de que unidade de negócio, que imagem roda, de que repositório, que identidade usa, e o que essa identidade alcança. O salto 11, `reach`, mostra que um atacante neste recurso chega a `db-pagamentos`, `comprovantes-pagamentos` e `logs-centralizados`.

À direita ficam os **fatos** que o Elasticsearch tem sobre o que foi percorrido: achados do recurso, da imagem e do repositório, riscos da unidade de negócio, incidentes anteriores. Listas cortadas sempre dizem quanto mostram ("mostrando 8 de 14"). No fim, a investigação pode ser salva como **caso de teste**.

## Caminhos de ataque: da internet ao pote de ouro

![Tela Caminhos de ataque: seis caminhos até "Dados de cartão" em ordem de prioridade, com o detalhe do primeiro e o motivo de ser explorável](../../../assets/screens/attack-paths.png)

Por onde alguém na internet chegaria ao que a organização mais precisa proteger. Os **potes de ouro** são declarados por pessoas, em `crown_jewels.yaml`. Aqui é "Dados de cartão", guardado em `db-pagamentos` e `comprovantes-pagamentos`.

Cada caminho tem uma prioridade, e a conta aparece por inteiro: exposição × explorabilidade × impacto × acesso × salto lateral. A prioridade só ordena os caminhos; não é uma medida de risco. O primeiro caminho passa pelo load balancer, pelo `api-checkout`, pela role dele e chega ao banco com acesso de escrita. Ele é explorável por dois achados críticos, um deles com exploit público.

Um caminho com a marca **lateral** usa uma conexão de rede observada entre dois recursos. Um caminho **potencial** existe no grafo, mas nenhum achado o torna explorável hoje.

## Triagem: quando ainda não se sabe o tipo de ataque

![Tela Triagem: relatório da triagem do IP 10.20.3.17, com hipóteses de técnica, evidência conferida, lacunas e caminhos de ataque](../../../assets/screens/triage.png)

Para um alerta que ainda não tem padrão, um agente com o Claude faz a primeira análise. Ele roda o padrão de triagem do tipo do observável (IP, identidade, credencial, imagem ou recurso) e devolve **hipóteses de técnica do ATT&CK**, cada uma com confiança, evidência e próximo passo.

O portal confere cada ID citado contra as respostas das ferramentas daquela execução. O que o agente inventou aparece marcado: "FND-X · não comprovado". As lacunas dizem o que faltou, separando falta de dados de falta de modelo. Se a técnica ainda não tem padrão, o botão "Pedir padrão" chama o assistente que rascunha um.

:::note
Os agentes rodam só sobre dados sintéticos. Com dados reais, as respostas das ferramentas saem da máquina para o provedor do modelo, e isso precisa de aval de segurança.
:::

## Investigar: conversar com o agente

![Tela Investigar: pergunta sobre as service accounts do api-checkout, resposta com evidência marcada, delegações, o grafo do que o agente achou e as consultas rodadas](../../../assets/screens/investigate.png)

Uma conversa livre com o agente de investigação. Você pergunta ("quais service accounts o `api-checkout` usa?") e recebe a resposta com a **evidência conferida**: cada ID citado vira uma etiqueta verde, se veio de uma ferramenta, ou vermelha, se não veio.

A tela também mostra:
- o que ficou sem resposta;
- as **delegações** para os agentes de triagem e de padrão;
- o grafo do que foi encontrado, que você pode continuar expandindo sem passar pelo agente;
- o plano do agente e cada consulta que ele rodou, com quanto ela trouxe ("mostrando 50 de 214 documentos").

Quando falta informação, o agente pergunta (aqui, "Qual rede?") e oferece as opções.

## Cypher: perguntas livres ao grafo

![Tela Cypher: consulta MATCH sobre o api-checkout, quatro linhas em tabela e o mesmo resultado desenhado como grafo](../../../assets/screens/cypher.png)

Quando nenhum padrão serve, o testador escreve Cypher direto. O resultado sai em tabela e em grafo. A consulta é só de leitura: uma escrita é recusada. Cada consulta tem limite de 10 s e de 1.000 linhas e fica registrada na auditoria.

## Ontologia: o contrato em vigor

![Tela Ontologia: os tipos em árvore com onde cada um mora, o histórico de versões, os defeitos do grafo, as 23 relações e os 17 padrões](../../../assets/screens/ontology.png)

A ontologia que está valendo, lida da COGL:
- os **tipos** em árvore, cada um com onde mora (`graph` no Neo4j, `facts` no Elasticsearch);
- as **relações** com origem, destino e descrição;
- os **padrões de investigação**;
- o **histórico de versões**, com quem aprovou e o commit.

O quadro "Defeitos do grafo" roda o `cogl verify` sobre a carga: aqui, 138 nós e 253 arestas conferidos, nenhum defeito.

## Editor: mudar a COGL com ajuda do servidor de linguagem

![Tela Editor: ontology.yaml aberto no editor, com autocomplete sugerindo o tipo Compute e o contador de erros e avisos](../../../assets/screens/editor.png)

A ontologia, os padrões e os potes de ouro abertos num editor com o **servidor de linguagem da COGL**. O editor mostra:
- erros e avisos enquanto você digita;
- autocomplete dos tipos e das relações (aqui, sugerindo `Compute`);
- a documentação ao passar o mouse;
- "ir para a definição".

Os adaptadores aparecem com cadeado: só leitura.

Salvar não muda nada em vigor. Cria uma **proposta de edição**, que segue o mesmo caminho de qualquer outra proposta.

![Editor com um rascunho do assistente de padrões aberto, mostrando a diferença para o padrão existente lado a lado](../../../assets/screens/draft-diff.png)

Quando o assistente de padrões rascunha um padrão novo ou uma mudança, o rascunho abre aqui, ao lado do que existe, para a pessoa revisar antes de salvar. Quem salva é o autor da proposta, e a evidência registra de onde veio o rascunho.

## Propostas: revisar e decidir

![Tela Propostas: lista de propostas pendentes da descoberta e o detalhe de uma relação nova, com diff, dependências, testes e as ações do aprovador](../../../assets/screens/proposals-approver.png)

Toda mudança na ontologia ou num adaptador chega como proposta. Ela pode vir da **descoberta automática** (um campo novo mapeado, uma relação nova, uma regra) ou do Editor. A lista vem em ordem de impacto, e o detalhe mostra:
- o diff;
- a evidência;
- as dependências (aqui, duas propostas que precisam ser aprovadas antes);
- os casos de teste que faltam rodar;
- os julgamentos.

As ações dependem do papel. O testador põe a proposta **em teste**: os dados que ela criaria são gravados marcados, sem mudar nada para ninguém. O aprovador aprova ou rejeita, com justificativa obrigatória se algum caso falhar.

## Casos: medir o efeito antes de aprovar

![Tela Casos: treze casos de teste salvos, cada um com o padrão, o observável e o horário, e o último resultado](../../../assets/screens/cases.png)

Os casos são investigações salvas com o resultado esperado: os IDs que cada salto e cada grupo de fatos deve trazer. Rodar um caso com e sem uma proposta, lado a lado, mostra o que ela muda, salto por salto. É assim que se mede o efeito de uma mudança na ontologia antes de aprová-la.

O resultado diz também quando foi rodado numa **versão antiga** da ontologia e precisa rodar de novo.

