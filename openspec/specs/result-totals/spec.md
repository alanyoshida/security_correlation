# result-totals Specification

## Purpose
Garante que quem lê um resultado do portal sabe se está vendo tudo. Todo resultado cortado por um limite traz o total real e quanto ficou de fora, e a tela mostra isso de forma visível.

## Requirements

### Requirement: Total em todo resultado cortado
Toda resposta da API que corta um resultado por limite SHALL trazer o total real encontrado, ou um mínimo quando o total não puder ser contado dentro do tempo limite. A tela MUST mostrar o corte de forma visível, como "mostrando 8 de 1.400", e nunca só o tamanho da lista devolvida.

#### Scenario: Lista sem corte
- **WHEN** o resultado cabe inteiro no limite
- **THEN** a tela mostra só a quantidade, sem aviso de corte

#### Scenario: Lista cortada
- **WHEN** o resultado passa do limite
- **THEN** a tela mostra quantos exibe, o total e um aviso de que não está tudo ali

### Requirement: Fatos da travessia
A travessia SHALL trazer, para cada grupo de fatos, o total real de documentos, além da lista devolvida. A tela SHALL mostrar o grupo como "mostrando N de M", com a opção de ver todos os devolvidos.

#### Scenario: Grupo maior que o limite
- **WHEN** um grupo de fatos tem mais documentos que o limite da busca
- **THEN** a resposta traz o total real do grupo, e a tela mostra quantos exibe e esse total

### Requirement: Candidatos limitados
A travessia SHALL devolver no máximo 50 candidatos do observável, com o total. Um observável com mais candidatos MUST aparecer como ambíguo, com o aviso de que só parte deles está na lista e a sugestão de informar a rede ou o escopo.

#### Scenario: IP repetido em muitas redes
- **WHEN** um IP sem rede corresponde a mais de 50 recursos
- **THEN** a resposta traz 50 candidatos e o total, e a tela pede a rede ou o escopo mostrando "50 de M"

### Requirement: Busca de entidade com total
A busca de entidade SHALL devolver o total de entidades que casam com o texto, além das devolvidas.

#### Scenario: Busca ampla
- **WHEN** a pessoa busca "pagamentos" e há mais entidades que o limite
- **THEN** a tela mostra "20 de M" e sugere refinar a busca

### Requirement: Cypher com total
Quando uma consulta da tela Cypher passa do limite de linhas, o servidor SHALL contar o total com uma consulta de contagem no mesmo tempo limite. Se a contagem não couber, a resposta SHALL dizer "mais de" o limite. A tela SHALL mostrar as linhas exibidas, as devolvidas e o total.

#### Scenario: Consulta grande
- **WHEN** a consulta devolve 3.000 linhas
- **THEN** a resposta traz 1.000 linhas e o total 3.000, e a tela diz quantas exibe de 3.000

### Requirement: Listas da tela com total
A lista de defeitos da tela Ontologia e os seletores de triagens e rascunhos guardados SHALL mostrar "N de M" quando cortam. A API de execuções guardadas SHALL devolver o total.

#### Scenario: Muitos defeitos
- **WHEN** o grafo tem 120 defeitos
- **THEN** a tela lista 50 e mostra "50 de 120 defeitos", mantendo a contagem por classe
