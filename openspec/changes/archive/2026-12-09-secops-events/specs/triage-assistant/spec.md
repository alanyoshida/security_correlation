## MODIFIED Requirements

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
