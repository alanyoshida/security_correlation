# Protocolo do segundo teste: LinkML

Escrito em 29 de novembro de 2026, **antes** de rodar o teste. Complementa `PROTOCOLO.md`: mesmos dados, mesmos mutantes (semente 42), mesmas medidas. O que mudar depois de ver os resultados entra em "Desvios" no relatório.

## Pergunta

O LinkML, uma linguagem de modelagem em YAML que gera OWL, SHACL e JSON Schema, pode substituir o nosso YAML próprio nos papéis de **modelo** (tipos, herança, relações, chaves) e de **regras sobre os dados do grafo**?

Os outros papéis do nosso YAML (padrões de investigação, adaptadores de fonte, propostas) ficam fora deste teste: o LinkML não se propõe a eles.

## Como a ontologia é escrita em LinkML

- Cada tipo vira uma classe, com `is_a` e `abstract`.
- Cada relação vira uma **classe de associação** (a ligação como objeto, com origem, destino, fonte, início, fim e confiança). É a forma que o LinkML oferece para ligação com propriedades.
- O que não tiver termo no LinkML vai em `annotations`.
- O arquivo é gerado por programa a partir do `ontologia.yaml`, como foi feito com o Turtle.

## Validadores

| Sigla | O que é |
|---|---|
| **V6** | Validador nativo do LinkML (`linkml.validator`, baseado em JSON Schema), sobre o grafo em JSON |
| **V7** | SHACL **gerado** pelo LinkML (`gen-shacl`), sem nenhuma regra escrita à mão, executado pelo pySHACL sobre o grafo em RDF |

Para comparação ficam os números já medidos: V0 (hoje) 9 de 18, V1 (Python estendido) 18 de 18, V2 (SHACL Core à mão) 16 de 18, V3 (SHACL com SPARQL à mão) 18 de 18.

## Hipóteses

**L1. Expressividade.** Pelo menos 90% das construções do `ontologia.yaml` que o código lê têm termo nativo do LinkML, sem `annotations`.
- Mesma tabela de construções do H1. A chave é contada como nativa (`identifier`, `unique_keys`); o resultado contando-a como própria também é informado.
- Refutada abaixo de 90%.

**L2. Fidelidade.** O arquivo LinkML, lido de volta pela biblioteca do LinkML, produz os mesmos tipos, pais e pares origem-destino que o YAML.
- Refutada por qualquer diferença.

**L3. Detecção sem regra escrita à mão.** O melhor entre V6 e V7 detecta por completo pelo menos 16 das 18 classes de defeito (o que o SHACL Core escrito à mão alcançou), sem alarme falso nos 41 controles.
- Refutada com menos de 16 classes, ou com qualquer controle reprovado.

**L4. Custo de escrita.** O arquivo LinkML tem no máximo o dobro do tamanho do YAML, em linhas e em caracteres.
- Refutada se passar do dobro em qualquer das duas.

**L5. Geração dos padrões.** `gen-owl`, `gen-shacl` e `gen-json-schema` rodam sem erro sobre o arquivo, e o OWL gerado contém as 27 classes com a mesma hierarquia.
- Refutada se algum gerador falhar ou se a hierarquia divergir.

**L6. Desempenho.** A validação do grafo original leva menos de 10 segundos (mediana de 5 execuções) em V6 e em V7.

## Critério de decisão

- **Adotar o LinkML para o modelo** faz sentido se L1, L2, L4 e L5 se sustentarem. L3 diz quantas regras ainda teriam de ser escritas à mão; os testes anteriores já mostraram que SHACL ou Python fecham qualquer lacuna.
- **Ficar com o YAML próprio e especificá-lo** faz sentido se L1, L2 ou L5 forem refutadas.
- Se só L4 for refutada, o resultado é inconclusivo e a decisão pesa tamanho contra o ganho de usar uma linguagem existente.

## Ameaças conhecidas de antemão

- As mesmas do primeiro protocolo: dados sintéticos e pequenos, um só autor, classes de defeito escolhidas por ele.
- O LinkML não tem o conceito de "relação com propriedades" como elemento de primeira classe. A classe de associação é uma escolha de modelagem do autor; outra modelagem poderia dar outro resultado.
- A conversão do grafo para o JSON e o RDF que o LinkML espera é escrita pelo autor. Um erro nela pode parecer falha do LinkML. Por isso o grafo original tem de ser aprovado antes de qualquer conclusão.
- O YAML original não declara as propriedades dos nós. O LinkML obriga a declará-las, o que aumenta o arquivo e muda a comparação de tamanho.
