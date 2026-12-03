# background-computations Specification

## Purpose
Calcula em segundo plano o que é pesado e só muda quando os dados ou a ontologia mudam: os defeitos do grafo e a descoberta. Quem muda os dados deixa uma marca, o portal recalcula quando a marca ou a versão da ontologia mudam, e cada resultado guardado diz de quando é e se está em dia.

## Requirements

### Requirement: Marca de mudança dos dados
Toda operação que muda os dados carregados SHALL registrar uma marca com um identificador novo, o tipo da operação, o horário e a versão da ontologia em uso. São elas: a carga completa, a carga de uma fonte, a recarga dos potes de ouro, pôr uma proposta em teste, descartar o teste e aprovar. Uma operação que falha MUST NOT registrar marca.

#### Scenario: Carga registra a marca
- **WHEN** a carga completa dos dados sintéticos termina
- **THEN** a última marca é do tipo carga completa, com a versão da ontologia em uso

#### Scenario: Teste de proposta registra a marca
- **WHEN** uma proposta é posta em teste
- **THEN** surge uma marca nova do tipo teste, com o identificador da proposta

### Requirement: Cálculo disparado pela mudança
O portal SHALL recalcular os defeitos do grafo e a descoberta, em segundo plano, quando a última marca ou a versão da ontologia diferem das do último resultado de cada cálculo. Ele SHALL conferir isso a cada 30 s e logo depois das próprias ações que mudam os dados. Cada cálculo MUST ter no máximo uma execução de cada vez, e uma marca que chega durante a execução MUST disparar outra execução ao fim.

#### Scenario: Carga feita pela linha de comando
- **WHEN** alguém roda a carga fora do portal
- **THEN** em até um ciclo de conferência os dois cálculos começam, sem ninguém pedir

#### Scenario: Nada mudou
- **WHEN** a última marca e a versão da ontologia são as do último resultado
- **THEN** nenhum cálculo roda

#### Scenario: Marca durante o cálculo
- **WHEN** uma marca nova chega enquanto os defeitos estão sendo calculados
- **THEN** o resultado em curso é guardado como desatualizado e um novo cálculo começa em seguida

### Requirement: Resultado guardado com a origem
Cada cálculo SHALL guardar o último resultado com a marca e a versão da ontologia de que partiu, o horário em que terminou e a duração. Um erro SHALL ficar registrado sem apagar o último resultado bom. O resultado guardado MUST sobreviver ao reinício do portal.

#### Scenario: Erro no cálculo
- **WHEN** o cálculo dos defeitos falha
- **THEN** o último resultado bom continua servido, e o estado mostra o erro e quando aconteceu

#### Scenario: Reinício do portal
- **WHEN** o portal reinicia sem mudança nos dados
- **THEN** o resultado guardado é servido e nada é recalculado

### Requirement: Defeitos servidos do resultado guardado
O endpoint dos defeitos do grafo SHALL devolver o resultado guardado, sem ler o grafo, com: quando foi calculado, a marca e a versão de que partiu, se está desatualizado e se há um cálculo em curso. Sem nenhum resultado ainda, SHALL dizer que o cálculo está em curso. A pessoa com o papel de testador SHALL poder pedir um novo cálculo; um leitor MUST NOT.

#### Scenario: Tela Ontologia
- **WHEN** um leitor abre a tela Ontologia
- **THEN** os defeitos aparecem com "calculado em" e a carga de origem, sem esperar a leitura do grafo

#### Scenario: Resultado desatualizado
- **WHEN** houve uma carga depois do último resultado e o novo cálculo ainda roda
- **THEN** a tela mostra o resultado anterior marcado como desatualizado, com o aviso de que um novo cálculo está em curso

#### Scenario: Leitor pede novo cálculo
- **WHEN** um leitor pede um novo cálculo
- **THEN** o pedido é recusado com 403

### Requirement: Descoberta depois de cada mudança
A descoberta SHALL rodar em segundo plano depois de cada mudança dos dados, com as mesmas regras da linha de comando: grava as propostas novas, mantém os julgamentos e os testes das pendentes e respeita as aprovadas e as rejeitadas. Ela MUST NOT aprovar nem rejeitar proposta. A tela Propostas SHALL mostrar quando a descoberta rodou por último, sobre qual marca, e quantas propostas pendentes ela gerou.

#### Scenario: Carga com campo novo
- **WHEN** uma carga traz uma fonte com um campo que identifica entidades e ainda não está mapeado
- **THEN** depois do cálculo, a proposta de mapeamento aparece como pendente na tela Propostas

#### Scenario: Decisão respeitada
- **WHEN** a descoberta roda de novo sobre os mesmos dados
- **THEN** uma proposta rejeitada com a mesma assinatura não volta e uma aprovada não reaparece

### Requirement: Cálculo pela linha de comando
Os cálculos SHALL poder rodar sem o portal, por linha de comando, um ou todos, guardando o resultado da mesma forma que o portal guarda.

#### Scenario: Depois de uma carga à mão
- **WHEN** alguém roda a linha de comando dos cálculos depois de carregar os dados
- **THEN** o portal serve esse resultado como em dia, sem recalcular
