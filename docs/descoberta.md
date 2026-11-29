# Descoberta de ontologia

A descoberta lê as fontes brutas no Elasticsearch, compara os valores com as entidades do grafo e propõe mudanças nos adaptadores e na ontologia. Ela não decide nada: quem aprova ou rejeita é uma pessoa, e a aprovação vale na hora.

Os comandos abaixo supõem o ambiente de `docs/spike/ambiente.md` no ar e carregado.

## O ciclo

```
fontes brutas (bruto-*)  ->  perfil  ->  casamento com o grafo  ->  proposta  ->  teste isolado
                                                                                      |
       próximas investigações  <-  reprocessa a fonte  <-  commit  <-  aprovação (pessoa)
```

## Descobrir

```bash
python3 -m discovery discover
```

O comando lista cada campo de cada fonte com a classificação e grava as propostas em `proposals/pending/`.

| Classificação | O que quer dizer |
|---|---|
| `proposal` | os valores casam com um tipo só (ou com uma linhagem só) acima do limite |
| `ambiguous` | casam com tipos de linhagens diferentes, por exemplo `Repository` e `Workload`; nada é escolhido |
| `ambiguous_values` | casam com um tipo, mas cada valor aponta para mais de uma entidade, como um IP privado repetido entre redes |
| `weak` | casam abaixo do limite de proposta |
| `no_match` | quase nenhum valor casa |
| `low_cardinality` | poucos valores distintos para identificar algo, como `prod` e `dev` |
| `already_mapped` | o adaptador da fonte já usa o campo |

Os limites ficam em `discovery/thresholds.yaml`. Os valores atuais foram calibrados para os dados sintéticos.

## Ler uma proposta

```bash
python3 -m discovery list
```

```bash
python3 -m discovery show <id>
```

A lista vem em ordem de impacto: primeiro as que dão BU a mais achados abertos, depois as que dão alvo a mais fatos, e depois as que criam mais arestas novas.

Cada proposta traz:

- **`diff`**: o que muda no adaptador e, para relação nova, na ontologia.
- **`evidence`**: a taxa de casamento, a normalização usada, amostras, contraexemplos e, para relações, o suporte, a cardinalidade e a sobreposição com arestas que já existem.
- **`impact`**: quantos fatos ganham alvo, quantos achados abertos ganham BU e quantas arestas são criadas.
- **`depends_on`**: as propostas de mapeamento que precisam ser aprovadas antes.

Há três espécies de proposta:

- `mapping`: um campo identifica entidades de um tipo existente;
- `rule`: um par de campos alimenta uma relação que a ontologia já tem;
- `new_relationship`: um par de campos revela uma ligação que a ontologia não tem. O nome sugerido (`LINKS_<FROM>_<TO>`) é provisório.

## Testar antes de decidir

```bash
python3 -m discovery test <id> [--relationship-name NOME]
```

O teste grava nos bancos o que a proposta criaria, marcado como `in_trial`. As investigações normais não veem esses dados. Para ver, informe a proposta:

```bash
python3 -m context.investigate --ip 10.20.3.17 --at 2026-11-20T03:12:00Z --network vpc-pagamentos-prod --proposal <id>
```

Sem `--proposal`, o mesmo comando mostra o resultado sem ela, para comparar.

- **O que testar.** Um mapeamento sozinho, numa fonte sem fatos, não cria nada. Teste a relação que depende dele: o teste já inclui os mapeamentos pendentes de que ela depende.
- **Relação nova.** Use `--relationship-name` para testar já com o nome final. Um padrão que cita esse nome passa a percorrer as arestas em teste.

Para retirar os dados em teste:

```bash
python3 -m discovery discard-test <id>
```

## Aprovar ou rejeitar

```bash
python3 -m discovery approve <id> --reviewer "Nome <email>" [--relationship-name NOME] [--justification TEXTO]
```

```bash
python3 -m discovery reject <id> --reviewer "Nome <email>" --reason TEXTO
```

A aprovação faz, nesta ordem:

1. Confere que a proposta está pendente, que as dependências foram aprovadas e, para relação nova, que há um nome final em maiúsculas.
2. Grava o adaptador e, para relação nova, acrescenta a relação em `ontology.yaml` abaixo do marcador `# --- Approved by proposal ---`. Os comentários do arquivo continuam lá. Relação nova sobe a versão menor da ontologia.
3. Registra a decisão em `ontology/history.yaml` e move a proposta para `proposals/approved/`.
4. Faz um commit só com esses arquivos, com quem aprovou como autor. Outros arquivos modificados no repositório ficam fora do commit.
5. Reprocessa a fonte nos bancos. A mudança vale nas investigações seguintes.

Se o commit falhar, os arquivos voltam ao que eram e a aprovação é recusada. A aprovação exige que o repositório tenha pelo menos um commit.

A rejeição guarda o motivo e descarta os dados em teste. A mesma proposta só volta se a evidência mudar.

## Desfazer

Reverta o commit da aprovação e reprocesse a fonte:

```bash
git revert <commit>
```

```bash
python3 -m context.load --source <fonte>
```

## Avaliar contra o gabarito

```bash
python3 -m discovery evaluate
```

O comando cria uma cópia da ontologia e remove dela a relação `USES_IDENTITY`, a regra que a usa e o mapeamento do projeto do Snyk. Em seguida recarrega os bancos com a cópia, roda a descoberta, compara com `data/synthetic/discovery_answer_key.json` e recarrega o estado normal. Ele apaga e recarrega os bancos locais duas vezes.

O relatório lista:

- **hits**: as mudanças esperadas que a descoberta propôs;
- **missing**: as esperadas que não apareceram;
- **acceptable**: propostas verdadeiras que o gabarito não exige, como a conta de um achado;
- **false_positives**: o resto;
- **traps**: cada campo que não deveria virar proposta, com o motivo esperado e o obtido.
