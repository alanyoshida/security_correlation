## MODIFIED Requirements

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
O agente da triagem MUST usar só as ferramentas somente leitura de investigação: listar padrões, resolver o observável, percorrer um padrão e buscar fatos. Ele MUST começar pelo padrão de triagem do tipo do observável e depois pode percorrer outros padrões existentes. Os padrões são:
- `TRIAGEM-IP` para um IP;
- `TRIAGEM-RECURSO` para um recurso;
- `TRIAGEM-IDENTIDADE` para uma identidade;
- `TRIAGEM-CREDENCIAL` para uma credencial;
- `TRIAGEM-IMAGEM` para uma imagem.

Um subtipo usa o padrão do tipo mais próximo acima dele.

#### Scenario: Começa pelo padrão de triagem
- **WHEN** a triagem roda para um IP
- **THEN** a primeira travessia da execução usa o `TRIAGEM-IP`

#### Scenario: Credencial começa pelo padrão da credencial
- **WHEN** a triagem roda para a chave `AKIASYNTEXEMPLO00001`
- **THEN** a primeira travessia da execução usa o `TRIAGEM-CREDENCIAL`, e o relatório fala da pessoa `ana.exemplo` e do `comprovantes-pagamentos`

#### Scenario: Observável sem padrão de triagem
- **WHEN** o observável é de um tipo que não tem padrão de triagem
- **THEN** a triagem é recusada antes de chamar o modelo, com uma mensagem que diz qual tipo não tem padrão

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
