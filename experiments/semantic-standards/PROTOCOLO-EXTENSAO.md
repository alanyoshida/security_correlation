# Protocolo do terceiro teste: LinkML com extensão própria

Escrito em 29 de novembro de 2026, **antes** de rodar o teste. Complementa `PROTOCOLO.md` e `PROTOCOLO-LINKML.md`. O que mudar depois de ver os resultados entra em "Desvios" no relatório.

## Pergunta

Se o modelo for escrito em LinkML e o que falta for colocado numa extensão nossa (anotações com vocabulário declarado), o resultado substitui o YAML próprio **sem perda**? E o que custa?

## O que já se sabia antes de rodar

Para escrever este protocolo li o código do LinkML 1.12.1. O mecanismo `instantiates` só confere duas coisas (`must_not_have_id_slot` e `must_be_inlined`). Ele **não** valida o valor de anotações. Portanto a pergunta "as ferramentas padrão validam as nossas anotações sozinhas?" já tem resposta provável (não), e o teste a confirma. A hipótese X1 trata do caminho que sobra: validar as anotações com o próprio validador do LinkML, contra um esquema da extensão.

## Como a extensão é escrita

- `ontologia/security.linkml.yaml` passa a guardar em `annotations`, de forma **estruturada** (listas e mapas, não texto achatado), tudo o que o YAML tem e o LinkML não: armazenamento, índice, descrição da chave, transitividade, atributos da relação, escada de correlação, atributos herdáveis, definições.
- `ontologia/extension.linkml.yaml` é o esquema da extensão: diz quais anotações existem, em que elemento, com quais valores.
- O arquivo continua gerado por programa a partir do `ontologia.yaml`.

## Hipóteses

**X1. O arquivo da ontologia é conferido tão bem quanto hoje.**
Dez classes de defeito no próprio arquivo da ontologia, até 5 mutantes por classe (semente 42; se houver menos lugares, todos):

| Classe | Defeito |
|---|---|
| M01 | pai que não existe |
| M02 | relação aponta para tipo que não existe |
| M03 | valor inválido de armazenamento |
| M04 | nome de chave nossa digitado errado (armazenamento, índice, transitiva) |
| M05 | relação duplicada |
| M06 | ciclo na hierarquia |
| M07 | tipo raiz sem armazenamento |
| M08 | tipo de fatos sem índice |
| M09 | palavra-chave da linguagem digitada errado (abstrato, pai) |
| M10 | valor inválido em transitiva |

Cada mutante é aplicado de forma equivalente ao YAML e ao arquivo LinkML. Verificadores:

| Sigla | O que é |
|---|---|
| **S0** | `validar_ontologia` do projeto sobre o YAML (hoje) |
| **S1** | Ferramentas padrão do LinkML, sem código nosso: validação do arquivo contra o metamodelo, carga pela biblioteca com resolução de todas as classes, e `linkml-lint` |
| **S2** | S1 mais a conferência da extensão: as anotações validadas pelo validador do LinkML contra `extension.linkml.yaml` |

Controles: o arquivo original e três edições inofensivas (descrição nova, tipo novo válido, relação nova válida).

- Sustentada se S2 detecta por completo as 10 classes, sem alarme falso nos controles, com no máximo 60 linhas de código nosso.
- Refutada caso contrário. O resultado de S0 e de S1 é informado para comparação.

**X2. A descoberta consegue editar o arquivo.**
Uma função equivalente a `editar_ontologia` (de `descoberta/decisao.py`) acrescenta uma relação aprovada ao arquivo LinkML como texto, sem reescrever o resto. Casos: cada uma das 16 relações é retirada e reposta, mais a proposta real `rel-331ea75f07` (17 casos).
- Critérios por caso: o arquivo relido tem a relação certa (origem, destino, descrição, proposta); a versão menor subiu; nenhuma linha anterior foi alterada ou removida, salvo a da versão.
- Sustentada com 17 de 17 e função com no máximo o dobro das linhas da atual. A função atual roda nos mesmos casos, sobre o YAML, como referência.

**X3. A leitura muda em um só lugar.**
Uma função de leitura, usando só PyYAML (sem a biblioteca do LinkML), devolve a partir do arquivo LinkML um dicionário **exatamente igual** ao que `yaml.safe_load(ontologia.yaml)` devolve hoje.
- Sustentada se a igualdade é exata, a função tem no máximo 80 linhas, e os validadores do projeto, recebendo esse dicionário, dão o mesmo resultado (zero erro) para a ontologia, os padrões e os adaptadores.
- Refutada por qualquer diferença.

**X4. Os outros arquivos podem ter a gramática escrita em LinkML.**
Esquemas LinkML para adaptador, padrão de investigação e proposta. Vale para as duas opções (a gramática do YAML próprio também poderia ser escrita assim), então não decide entre elas.
- Todos os arquivos reais do projeto têm de ser aceitos. Mutantes de digitação (uma chave renomeada por vez, nos dois primeiros níveis): pelo menos 95% rejeitados.

**X5. Medidas descritivas, sem hipótese.**
Linhas para declarar um tipo e uma relação; tempo de leitura; número de pacotes instalados; avisos do `linkml-lint`; se `gen-doc`, `gen-owl`, `gen-shacl` e `gen-json-schema` rodam sobre o arquivo com a extensão; e a repetição de L3 (detecção nos 221 grafos) com o arquivo novo, para confirmar que a extensão não mudou o que já foi medido.

## Critério de decisão

- **Recomendar LinkML com extensão** se X1, X2 e X3 se sustentarem. Nesse caso o que os testes anteriores chamaram de lacuna de expressividade (L1) está coberto por um mecanismo conferido, e a reescrita fica limitada a pontos medidos.
- **Recomendar o YAML próprio especificado** se qualquer uma das três for refutada.
- Os vereditos de L1 a L6 ficam como registrados. Tamanho do arquivo (L4) e regras escritas à mão (L3) entram na recomendação como custos, não como critério.

## Ameaças conhecidas de antemão

- As dos protocolos anteriores: dados sintéticos e pequenos, um só autor.
- As classes M01 a M10 foram escolhidas pelo autor, que conhece o validador atual. Para reduzir o viés, incluem defeitos que o validador atual talvez não pegue (M04, M09, M10).
- X2 e X3 medem funções escritas pelo autor para o experimento, não o projeto migrado. Elas mostram que o caminho existe e quanto código pede, não que a migração inteira está feita.
- X3 lê o arquivo como YAML puro. Isso só vale enquanto o arquivo não usar recursos do LinkML que exigem a biblioteca (importar outros esquemas, mixins). É uma restrição a mais no perfil.
- As 60, 80 linhas e o "dobro" são limites escolhidos pelo autor.
