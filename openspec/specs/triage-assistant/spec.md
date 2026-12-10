# triage-assistant Specification

## Purpose
Investiga um alerta avulso quando ainda não se sabe o tipo de ataque. O agente usa o padrão de triagem e as ferramentas somente leitura, e entrega contexto, hipóteses de técnica com evidência conferida, o próximo padrão a rodar e as lacunas que impediram uma conclusão.

## Requirements

### Requirement: Triagem de um alerta avulso
Quem tem o papel testador SHALL poder rodar a triagem sobre um alerta que não está salvo como caso. A entrada é:
- o tipo do observável, escolhido numa lista com os tipos que têm padrão de triagem na ontologia em uso, cada um com um exemplo;
- o observável;
- o horário;
- a rede ou o escopo, opcionais;
- uma descrição livre de até 2.000 caracteres.

Sem a chave da API, a triagem aparece desligada, com o motivo, como o agente de teste.

#### Scenario: Triagem sem chave
- **WHEN** a chave da API não está configurada
- **THEN** a opção de rodar a triagem aparece desligada, com o motivo

#### Scenario: Triagem do IP do cenário
- **WHEN** o testador roda a triagem para o IP do cenário sintético, no horário e na rede do alerta, com a descrição "conexão de saída para destino desconhecido"
- **THEN** o relatório traz o recurso, a conta, o cluster, a identidade, o alcance (inclusive a outra conta) e o incidente anterior, todos citados pelos IDs que as ferramentas devolveram

#### Scenario: Observável ambíguo
- **WHEN** o testador roda a triagem para o IP do cenário sem rede nem escopo
- **THEN** o relatório diz que o IP corresponde a mais de um recurso, lista os candidatos e pede a rede ou o escopo, sem escolher um

#### Scenario: Lista de tipos
- **WHEN** o testador abre a triagem
- **THEN** a lista de tipos traz o endereço, o recurso, a identidade, a credencial e a imagem, cada um com o padrão que vai usar

### Requirement: Padrão e ferramentas da triagem
O agente da triagem MUST usar só as ferramentas somente leitura de investigação: listar padrões, resolver o observável, percorrer um padrão, buscar fatos e buscar eventos. Ele MUST começar pelo padrão de triagem do tipo do observável e depois pode percorrer outros. Os padrões são `TRIAGEM-IP`, `TRIAGEM-RECURSO`, `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` e `TRIAGEM-IMAGEM`.

Um subtipo usa o padrão do tipo acima mais próximo.

#### Scenario: Começa pelo padrão de triagem
- **WHEN** a triagem roda para um IP
- **THEN** a primeira travessia da execução usa o `TRIAGEM-IP`

#### Scenario: Credencial começa pelo padrão da credencial
- **WHEN** a triagem roda para a chave `AKIASYNTEXEMPLO00001`
- **THEN** a primeira travessia da execução usa o `TRIAGEM-CREDENCIAL`, e o relatório fala da pessoa `ana.exemplo` e do `comprovantes-pagamentos`

#### Scenario: Observável sem padrão de triagem
- **WHEN** o observável é de um tipo que não tem padrão de triagem
- **THEN** a triagem é recusada antes de chamar o modelo, com uma mensagem que diz qual tipo não tem padrão

#### Scenario: Atividade guiada pelo padrão
- **WHEN** a triagem roda para o IP do cenário, no horário e na rede do alerta, e o padrão traz a seção `activity`
- **THEN** a triagem busca os eventos do recurso na janela do alerta, e o relatório cita o processo que chamou o destino de C2 pelo ID do evento

### Requirement: Relatório de triagem com estrutura fixa
A triagem SHALL terminar com um relatório estruturado:

- o contexto da entidade do alerta em texto (um recurso, uma identidade, uma credencial ou uma imagem);
- as hipóteses, cada uma com:
  - a técnica (ID do ATT&CK ou rótulo livre);
  - a confiança (baixa, média ou alta);
  - os IDs que a sustentam;
  - o próximo padrão, ou nenhum;
- as lacunas.

Uma execução que termina sem relatório MUST aparecer como incompleta, com o motivo.

#### Scenario: Relatório completo
- **WHEN** a triagem do IP do cenário termina
- **THEN** o portal mostra o contexto, as hipóteses com confiança, IDs e próximo padrão, e as lacunas

#### Scenario: Execução interrompida
- **WHEN** o agente atinge o limite de 15 rodadas antes de entregar o relatório
- **THEN** o portal mostra a execução como incompleta, com o motivo e as chamadas de ferramenta feitas

### Requirement: Próximo padrão existente
O próximo padrão de uma hipótese MUST ser um padrão que existe. Quando nenhum padrão existente serve, o relatório MUST dizer isso e sugerir o assistente de padrões.

#### Scenario: Hipótese com padrão existente
- **WHEN** a evidência aponta comunicação de saída por protocolo de aplicação
- **THEN** a hipótese T1071 vem com o próximo padrão `T1071`, e o portal oferece rodá-lo na tela de travessia

#### Scenario: Hipótese sem padrão
- **WHEN** o agente propõe uma técnica que não tem padrão na ontologia
- **THEN** a hipótese vem sem próximo padrão, com a sugestão de usar o assistente de padrões a partir deste relatório

### Requirement: Evidência conferida
O portal SHALL conferir cada ID citado nas hipóteses contra as respostas das ferramentas daquela execução. Um ID que não apareceu em nenhuma resposta MUST ser marcado como não comprovado, na hipótese e no resumo da execução. Uma hipótese sem nenhum ID comprovado MUST aparecer como sem evidência.

#### Scenario: ID inventado
- **WHEN** o modelo cita na hipótese um ID de achado que nenhuma ferramenta devolveu
- **THEN** o relatório mostra esse ID marcado como não comprovado, e o resumo conta uma citação não comprovada

### Requirement: Lacunas separadas por tipo
As lacunas do relatório SHALL dizer se faltam dados ou se falta modelo.

- **Falta de dados:** um salto do padrão que não alcançou nenhuma entidade.
- **Falta de modelo:** uma relação ou um tipo que a investigação precisaria e a ontologia não tem.

#### Scenario: Salto vazio
- **WHEN** o salto `service` do `TRIAGEM-IP` não alcança nada nos dados sintéticos
- **THEN** o relatório lista uma lacuna de dados para esse salto

### Requirement: A triagem não escreve e é guardada
A triagem MUST NOT ter ferramenta que altere o grafo, os índices, as propostas, os casos ou a ontologia. Cada execução SHALL ser guardada com o alerta, o relatório, as chamadas de ferramenta, o modelo, o uso de tokens, quem rodou e o horário. A chamada e as recusas SHALL ir para a auditoria.

#### Scenario: Nada muda
- **WHEN** a triagem roda até o fim
- **THEN** o grafo, os índices de fatos, as pastas de propostas, de casos e da ontologia ficam iguais, e há um registro da execução nos resultados e na auditoria

#### Scenario: Salvar como caso
- **WHEN** o testador decide guardar a triagem como caso de teste
- **THEN** o portal abre o fluxo de salvar caso que já existe, com o observável, o horário, a rede e o padrão escolhido pela pessoa; a triagem sozinha não cria o caso
