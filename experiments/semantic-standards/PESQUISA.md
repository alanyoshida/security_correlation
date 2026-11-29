# Pesquisa: estado dos padrões e das ferramentas

Levantamento feito em 29 de novembro de 2026, em fontes primárias sempre que possível (páginas do W3C, repositórios e notas de versão). Cada item traz a fonte. O que não pôde ser confirmado está marcado.

## 1. RDF 1.2 e o "RDF-star"

**O RDF 1.2 ainda não é Recomendação do W3C.**

| Documento | Última versão | Estado |
|---|---|---|
| RDF 1.2 Concepts | 16 nov 2026 | Candidata a Recomendação (rascunho) |
| RDF 1.2 Semantics | 24 set 2026 | Candidata a Recomendação (rascunho) |
| RDF 1.2 Turtle | 11 nov 2026 | Rascunho de trabalho |
| SPARQL 1.2 Query | 19 nov 2026 | Rascunho de trabalho |

Fontes: <https://www.w3.org/TR/rdf12-concepts/>, <https://www.w3.org/TR/rdf12-semantics/>, <https://www.w3.org/TR/rdf12-turtle/>, <https://www.w3.org/TR/sparql12-query/>. Não foi encontrada data prevista para a Recomendação.

**O desenho final é diferente do RDF-star antigo.**
- No RDF 1.2, a tripla usada como termo (`<<( s p o )>>`) só pode ficar na posição de objeto. Os metadados ficam num nó chamado reificador, ligado por `rdf:reifies`. Vários reificadores podem apontar para a mesma tripla.
- No RDF-star do grupo comunitário, a tripla citada podia ser sujeito e recebia os metadados direto.
- Um termo de tripla não é afirmado por si só. A forma de anotação `s p o ~ :id {| ... |}` afirma a tripla e a anota.
- Consequência prática: dados e consultas escritos para o RDF-star antigo não são portáveis sem conversão. O GraphDB e o Stardog ainda implementam o antigo; a documentação do Stardog diz que o recurso não é recomendado para projetos novos (<https://docs.stardog.com/query-stardog/edge-properties>).

**Suporte em bibliotecas**

| Ferramenta | RDF 1.2 | Fonte |
|---|---|---|
| rdflib 7.6.0 (Python) | Não. Acompanhamento aberto desde ago 2026, sem versão prevista | <https://github.com/RDFLib/rdflib/issues/3524> |
| pyoxigraph 0.5.13 (Python) | Sim. O RDF-star antigo foi removido na 0.5.0 | <https://github.com/oxigraph/oxigraph/blob/main/CHANGELOG.md> |
| Apache Jena 6.1.0 | Sim | <https://mail-archive.com/users@jena.apache.org/msg21266.html> |
| Eclipse RDF4J 6.0.0 | Sim | <https://rdf4j.org/release-notes/6.0.0/> |
| Amazon Neptune | Não (só SPARQL 1.1) | <https://docs.aws.amazon.com/neptune/latest/userguide/feature-sparql-compliance.html> |

**Não existe mapeamento padronizado entre grafo de propriedades e RDF.** O padrão ISO GQL (ISO/IEC 39075:2024) trata só de grafos de propriedades. Usar o reificador para as propriedades da aresta é convenção, não norma.

## 2. SHACL e OWL

**SHACL 1.2 inteiro está em rascunho de trabalho.** A única Recomendação continua sendo o SHACL de 2017. Fonte: <https://www.w3.org/TR/shacl12-core/> (versão de 26 nov 2026).

**O SHACL 1.2 Core define a validação de metadados de ligação**: `sh:reifierShape` e `sh:reificationRequired` (seção 6.10.8.5). O recurso não está marcado como "em risco", mas o documento todo ainda pode mudar.

**Suporte em validadores**

| Validador | SHACL 2017 | SHACL 1.2 / RDF 1.2 | Fonte |
|---|---|---|---|
| pySHACL 0.40.2 | Core, SPARQL, regras avançadas | Nenhuma menção; depende do rdflib | <https://pypi.org/project/pyshacl/> |
| Apache Jena SHACL | Core, SPARQL | Parte do vocabulário 1.2, sem `reifierShape` | <https://jena.apache.org/documentation/shacl/> |
| TopBraid SHACL 1.5.0 | Core, SPARQL, regras | Nenhuma menção | <https://github.com/TopQuadrant/shacl> |
| RDF4J ShaclSail | Subconjunto do Core, SPARQL | RDF 1.2 sim; SHACL 1.2 sem menção | <https://rdf4j.org/documentation/programming/shacl/> |
| rudof 0.3.42 (Rust, com Python) | Sim | Lê RDF 1.2; a documentação não cita SHACL 1.2 | <https://github.com/rudof-project/rudof> |

O teste exploratório deste experimento (`explorar_rudof.py`) mostrou que o rudof 0.3.42 **executa** `sh:reifierShape` e `sh:reificationRequired`, embora a documentação não diga.

**OWL deduz, não valida.**
- OWL 2 Primer, seção 4.8: uma declaração de domínio ou alcance "não é uma restrição sobre o conhecimento, mas permite ao raciocinador inferir mais conhecimento". <https://www.w3.org/TR/owl2-primer/>
- OWL adota mundo aberto e não supõe nomes únicos (Primer, seções 2 e 4.7).
- `owl:hasKey` só vale para indivíduos nomeados, e uma chave repetida faz os dois indivíduos serem considerados o mesmo. Não é relatada como erro. <https://www.w3.org/TR/owl2-syntax/>
- OWL é monotônico e não expressa "herda do ancestral mais específico, salvo exceção". Fonte secundária: <https://www.w3.org/2005/04/FSWS/Submissions/45/w3c-ws-submission.html>. Não foi encontrado texto normativo do W3C com essa frase.

**Editar Turtle por programa perde comentários.** Comentário não faz parte do modelo RDF. Não foi encontrada ferramenta confirmada que edite Turtle preservando comentários.

## 3. Ontologias públicas de segurança

| Ontologia | Formato | Regras SHACL | Observação | Fonte |
|---|---|---|---|---|
| MITRE D3FEND 1.6.0 | OWL (Turtle, JSON-LD) | Não | Licença MIT. Cerca de 4.400 classes (contagem do arquivo, não oficial). Traz as técnicas ATT&CK como classes | <https://d3fend.mitre.org/resources/ontology/> |
| UCO 1.5.0 | OWL e SHACL juntos | Sim | Apache-2.0 | <https://github.com/ucoProject/UCO> |
| STIX 2.1 | JSON | Não | Não há OWL oficial no padrão. Um comitê da OASIS publicou arquivos OWL em 2020; estado atual não verificado | <https://lists.oasis-open.org/archives/tac/202006/msg00002.html> |
| SEPSES | RDF | Sim | CVE, CWE, CAPEC, CPE e ATT&CK | <https://github.com/sepses/cyber-kg-converter> |

A UCO é o exemplo mais próximo do que este experimento testa: vocabulário em OWL e validação em SHACL no mesmo arquivo.

## 4. Neo4j e o plugin neosemantics (n10s)

- **Versão para o Neo4j 5.26:** `5.26.0`, publicada em 2 set 2025. Instala pela variável `NEO4J_PLUGINS='["n10s"]'` nas imagens 5.26. Nas imagens 2025.x em diante o atalho não existe. Fonte: <https://github.com/neo4j-labs/neosemantics/releases>.
- **Manutenção:** o projeto não está arquivado, mas o README o chama de "projeto experimental do Neo4j Labs, fora da linha de produtos com suporte". Há cerca de dez correções abertas sem merge desde maio de 2026, entre elas correções de SHACL.
- **Importação de ontologia:** importa só classes, subclasses, propriedades, subpropriedades, domínio e alcance. Ignora `unionOf`, transitividade, restrições e anotações. Fonte: `importing-ontologies.adoc` no ramo 5.26.
- **SHACL:** a documentação diz que cobre "uma parte significativa, mas não tudo". Pelo código-fonte, **não** há suporte a `sh:or`, `sh:lessThan`, `sh:sparql`, `sh:targetSubjectsOf` nem `sh:targetObjectsOf`. **Propriedades guardadas na relação não são validadas**: o validador só lê o tipo da relação e as propriedades dos nós.
- **RDF-star:** o plugin importa e exporta o RDF-star antigo (tripla como sujeito), não o RDF 1.2.
- **Restrições nativas do Neo4j:** existência de propriedade, tipo de propriedade e chave são exclusivas da edição Enterprise. Na Community só há unicidade. Fonte: <https://neo4j.com/docs/cypher-manual/5/constraints/>.

Este experimento confirmou na prática a instalação no Neo4j 5.26.34 Community e os limites do SHACL do plugin (`rodar_n10s.py`).

## 5. Outras linguagens candidatas

Levantamento complementar de 29 de novembro de 2026, feito depois do primeiro relatório, para responder se existe uma linguagem pronta que cubra o que o nosso YAML faz.

### LinkML

- **Versão:** `linkml` 1.12.1, de 13 out 2026, Python 3.10 a 3.14, licença Apache-2.0. Fonte: <https://pypi.org/pypi/linkml/json>.
- **Quem usa:** NMDC e CRDC-H constam no registro oficial (<https://linkml.io/linkml-registry/registry/>). Biolink Model, Monarch e Alliance of Genome Resources aparecem em fontes secundárias. A comunidade é sobretudo de biomedicina.
- **Geradores:** JSON Schema, OWL, SHACL, ShEx, RDF, Pydantic, SQL, GraphQL, TypeDB e outros. **Não há gerador para Cypher nem para Neo4j.** Fonte: <https://linkml.io/linkml/generators/index.html>.
- **O que o metamodelo tem:** `is_a`, `abstract`, `mixin`, `identifier`, `unique_keys`, `required`, `multivalued`, listas de valores, `pattern`, mínimo e máximo, `rules`, `annotations`.
- **Relação com propriedades:** a documentação recomenda duas famílias de classes, uma para nós e outra para arestas, e afirma que "não há padrão acordado para esquematizar grafos de propriedades". Existem os marcadores `represents_relationship` e `relational_role`, em estado de teste. Não foi encontrado gerador ou validador que aja sobre eles. Fonte: <https://linkml.io/linkml/howtos/model-property-graphs.html>.
- **Validação:** o validador padrão é baseado em JSON Schema e valida uma instância por vez. Não há plugin documentado para `unique_keys` nem para integridade de referência. O gerador de SHACL é rotulado "beta" e não trata `unique_keys`. Fonte: <https://linkml.io/linkml/code/validator.html>.

### Google SecOps: modelo de entidades do UDM e YARA-L

- **Entidade:** tem `metadata` (com `interval`, que dá a validade), `entity` e `relations`. Cada relação tem `entity`, `entity_type`, `relationship` e `direction`. Fonte: <https://docs.cloud.google.com/chronicle/docs/reference/udm-field-list>.
- **Listas fixas:** as relações são OWNS, ADMINISTERS, MEMBER, EXECUTES, DOWNLOADED_FROM e CONTACTS. Os tipos de entidade são ASSET, USER, GROUP, RESOURCE, IP_ADDRESS, CIDR_BLOCK, FILE, DOMAIN_NAME, URL, MUTEX, METRIC e AI. Não foi encontrada forma documentada de acrescentar tipos.
- **Ingestão própria:** é possível, pela API `entities:import`. A antiga `entities:batchCreate` está descontinuada, com desligamento em 20 jul 2027.
- **Uso em regras:** o YARA-L lê esse contexto com o prefixo `graph.`, e a entidade só casa com o evento se o horário do evento cair no intervalo dela. Fonte: <https://docs.cloud.google.com/chronicle/docs/detection/context-aware-analytics>.
- **YARA-L 2.0:** linguagem de busca e de regras de detecção sobre eventos e entidades do UDM. Não tem construção para declarar tipos de entidade, tipos de relação ou esquema. Fonte: <https://docs.cloud.google.com/chronicle/docs/yara-l/yara-l-overview>.

### STIX 2.1

O objeto de relacionamento tem `relationship_type`, `source_ref`, `target_ref`, `start_time` e `stop_time`. As propriedades comuns incluem `confidence` (inteiro de 0 a 100), `created_by_ref`, `created`, `modified` e `external_references`. Fonte: <https://github.com/oasis-open/cti-stix2-json-schemas>.

### OCSF

- Versão 1.10, de 20 nov 2026. É extensível por extensões e perfis.
- **Correção ao que foi dito antes:** o OCSF tem objetos `Graph`, `Node` e `Edge`. A aresta tem origem, destino, relação e dados livres, mas não tem validade nem confiança, e o grafo vai embutido dentro de eventos e achados. Não é uma linguagem para declarar tipos de relação. Fonte: <https://schema.ocsf.io/1.10.0/objects/edge>.

### Elastic

- **Entity store:** disponível desde a versão 9.4, com entidades de usuário, host e serviço, e um tipo genérico. Resolução de entidades e relações estão em prévia. Não foi confirmado se o cliente pode estender o esquema. Fonte: <https://www.elastic.co/docs/solutions/security/advanced-entity-analytics/entity-store>.
- **Correção ao que foi dito antes:** o ECS tem um conjunto de campos `entity.*`, a maior parte em beta, e relações `entity.relationships.{administers, depends_on, owns, supervises}`. É uma lista fixa, sem validade nem confiança por relação. Fonte: <https://www.elastic.co/docs/reference/ecs/ecs-entity>.

### CACAO

Security Playbooks 2.0 é uma Especificação de Comitê da OASIS de 27 nov 2023, não um Padrão OASIS. Descreve fluxos de resposta em JSON (passos, condições, comandos). Não descreve travessia de grafo nem esquema de dados. Fonte: <https://docs.oasis-open.org/cacao/security-playbooks/v2.0/security-playbooks-v2.0.html>.

### Linguagens de esquema para grafo de propriedades

| Linguagem | Tipos de nó com herança | Relação com propriedades | Validador | Observação |
|---|---|---|---|---|
| Neo4j GRAPH TYPE (Cypher 25) | Não confirmado | Sim | O próprio banco | Disponível desde 2026.06, **só na edição Enterprise** e no Aura. O projeto usa a 5.26 Community |
| ISO GQL, tipos de grafo | Não | Sim | Depende do banco | Recurso opcional do padrão; pouco implementado |
| PG-Schema | Sim | Sim | Nenhum de produção encontrado | Proposta acadêmica |
| TypeDB TypeQL | Sim | Sim | O próprio banco | Maduro, mas exige trocar o Neo4j pelo TypeDB |
| Cartography | Não | Sim | Só a estrutura da carga | Classes Python, não uma linguagem |
| Biblioteca GraphQL do Neo4j | Não | Sim | Não valida dados | Define uma API, não um esquema |

Fontes: <https://neo4j.com/docs/cypher-manual/current/schema/graph-types/>, <https://arxiv.org/abs/2211.10962>, <https://typedb.com/docs/typeql-reference/schema/define/>, <https://docs.cartography.dev/dev/writing-intel-modules.html>.

## O que continua sem confirmação

- Data em que RDF 1.2 e SHACL 1.2 viram Recomendação.
- Se a versão mais recente do GraphDB já adota o RDF 1.2.
- Por que a checagem por caminho inverso do n10s falhou em 4 de 5 casos feitos à mão neste experimento.
- Se o cliente pode estender o esquema do entity store do Elastic.
- A sintaxe detalhada do GRAPH TYPE do Neo4j e se ele aceita herança de tipos.
