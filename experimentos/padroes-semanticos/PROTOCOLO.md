# Protocolo do experimento: padrões semânticos na ontologia

Escrito em 29 de novembro de 2026, **antes** de rodar qualquer teste. As hipóteses, as medidas e os critérios de decisão abaixo não mudam depois de ver os resultados. O que precisar mudar entra na seção "Desvios do protocolo" do relatório.

## Pergunta

A ontologia do projeto, hoje num YAML próprio, deve passar a ser escrita em RDFS, OWL, SHACL e Turtle, mantendo o Neo4j como banco?

## Objetos comparados

| Sigla | O que é |
|---|---|
| **V0** | Verificações que o projeto faz hoje sobre o grafo (as do teste `test_segue_a_ontologia`), copiadas sem alteração |
| **V1** | V0 estendido em Python para cobrir todas as classes de defeito do experimento |
| **V2** | SHACL Core, validado com pySHACL |
| **V3** | SHACL Core mais restrições SHACL-SPARQL, validado com pySHACL |
| **V4** | Inferência OWL (perfil RL, biblioteca owlrl), com classes disjuntas declaradas |
| **V5** | Validação SHACL dentro do Neo4j pelo plugin neosemantics, se ele puder ser instalado num contêiner separado |

## Dados

O grafo sintético do projeto, lido do Neo4j local somente para leitura, depois da carga completa. Ele é o **controle**: por construção não tem defeito, e todo validador deve aprová-lo.

## Hipóteses

Cada hipótese está escrita de modo que o resultado possa refutá-la.

**H1. Expressividade.** Pelo menos 90% das construções do `ontologia.yaml` que o código do projeto lê têm equivalente em termos padronizados (RDF, RDFS, OWL ou SHACL), sem vocabulário próprio.
- Medida: cada construção do YAML é classificada como *padrão*, *anotação própria*, *só texto* ou *sem equivalente*. A classificação é feita por tabela fixa, registrada no código.
- Refutada se a parcela *padrão* ficar abaixo de 90%.

**H2. Fidelidade.** A ontologia em Turtle, lida de volta, produz exatamente os mesmos tipos, pais e pares origem-destino de relação que o YAML.
- Medida: comparação estrutural depois de traduzir os nomes.
- Refutada por qualquer diferença.

**H3. Detecção de defeitos.** SHACL (V3) detecta pelo menos tantas classes de defeito quanto o Python estendido (V1), sem alarme falso.
- Medida: teste de mutação. Para cada uma das classes de defeito abaixo, até 10 mutantes, cada um com um defeito único plantado num elemento sorteado (semente 42). Um validador *detecta* o mutante se reprova o grafo.
- Controles negativos: o grafo original e 4 alterações válidas, que ninguém deve reprovar.
- Refutada se V3 detectar menos classes que V1, ou se reprovar algum controle.

**H4. OWL sozinho não valida.** A inferência OWL sem classes disjuntas (V4a) não reprova nenhum mutante de tipo errado na ponta de uma relação; em vez disso, atribui o tipo esperado ao nó.
- Refutada se V4a reprovar algum desses mutantes.

**H5. Tempo na ligação.** Existe pelo menos uma forma padronizada de guardar fonte, início e fim em cada ligação que atende, ao mesmo tempo, quatro requisitos: (a) as bibliotecas Python a leem; (b) responde corretamente à pergunta "quem tinha o IP 10.20.3.17 da rede vpc-pagamentos-prod em 20/11/2026 às 03:12Z" e às duas armadilhas do gabarito; (c) preserva duas ligações iguais com períodos diferentes; (d) pode ser validada por SHACL Core.
- Formas testadas: reificação clássica (`rdf:Statement`), relação como nó (n-ária) e termos de tripla do RDF 1.2.
- Refutada se nenhuma forma atender aos quatro.

**H6. Custo de escrita.** A ontologia em Turtle mais SHACL tem no máximo o dobro do tamanho do YAML, em linhas e em caracteres.
- Refutada se passar do dobro em qualquer das duas medidas.

**H7. Desempenho.** A validação SHACL do grafo sintético leva menos de 10 segundos (mediana de 5 execuções).
- Refutada se a mediana passar de 10 segundos.

**H8. Edição automática.** Acrescentar uma relação por programa, como a descoberta faz ao aprovar uma proposta, preserva os comentários do arquivo.
- Medida: número de linhas de comentário antes e depois, em Turtle (rdflib) e em YAML (PyYAML), e com acréscimo textual nos dois.
- Refutada para um formato se ele perder comentários no caminho que seria usado.

## Classes de defeito (H3)

| Código | Defeito plantado | Já é regra hoje? |
|---|---|---|
| D01 | Nó com tipo que não existe na ontologia | sim |
| D02 | Nó com tipo abstrato | sim |
| D03 | Ligação partindo de um tipo não permitido | sim |
| D04 | Ligação chegando a um tipo não permitido | sim |
| D05 | Ligação com nome de relação desconhecido | sim |
| D06 | Ligação sem fonte | sim |
| D07 | Ligação sem data de início | sim |
| D08 | Data de fim anterior à de início | não |
| D09 | Data de início que não é data | não |
| D10 | Ligação para um nó que não existe | não (o Neo4j descarta em silêncio) |
| D11 | Nó sem a propriedade que compõe a chave (digest da imagem, rede do endereço) | não |
| D12 | Dois nós com a mesma chave (duas imagens com o mesmo digest) | não |
| D13 | Ligação inferida sem grau de confiança | regra escrita, não verificada |
| D14 | Grau de confiança fora de 0 a 1 | não |
| D15 | Relação de fatos gravada como aresta do grafo | não |
| D16 | Valor fora da lista permitida (nível do escopo, nível de acesso) | não |
| D17 | Recurso sem nenhuma ligação com um escopo | não |
| D18 | O mesmo endereço atribuído a dois recursos em períodos que se sobrepõem | não |

## Controles negativos (H3)

| Código | Alteração válida |
|---|---|
| N0 | Grafo original |
| N1 | Ligação nova usando um subtipo onde a relação declara o tipo pai |
| N2 | Ligação encerrada, com fim depois do início |
| N3 | Segunda ligação entre o mesmo par, com período que não se sobrepõe |
| N4 | Ligação inferida com confiança 0,8 |

## Critério de decisão

- **Adotar o padrão como fonte** faz sentido se H1, H2, H3, H5 e H6 se sustentarem.
- **Manter o YAML e exportar o padrão** faz sentido se H2 e H3 se sustentarem, mas H1, H5 ou H6 forem refutadas.
- **Ficar só no YAML** faz sentido se H2 ou H3 forem refutadas.

H4, H7 e H8 informam riscos e custos, mas não decidem sozinhas.

## Reprodutibilidade

Um único comando roda tudo e grava `resultados/resultados.json`. As versões das bibliotecas, a semente e a contagem do grafo ficam no mesmo arquivo. Nada do experimento grava nos bancos nem altera arquivos fora desta pasta.

## Ameaças à validade conhecidas de antemão

- Os dados são sintéticos e pequenos (cerca de 120 nós). Desempenho e ambiguidade em dados reais não são medidos.
- Quem escreveu as regras nos dois lados é o mesmo autor, que conhece os defeitos plantados. A comparação mede o que cada linguagem *consegue* expressar, não o que alguém acertaria às cegas.
- As classes de defeito foram escolhidas pelo autor. Classes não listadas não são medidas.
- Só um validador SHACL é testado em Python. Outros podem se comportar de outra forma.
