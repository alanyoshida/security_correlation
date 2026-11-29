# Proposal

## Why

O time de resposta a incidentes recebe alertas no Google SecOps e precisa descobrir, à mão e em vários sistemas, a quem pertence o recurso ou a identidade envolvida, o que ela alcança, qual código roda ali e quais vulnerabilidades, falhas de postura e riscos já são conhecidos. Queremos que um agente de IA faça essa correlação e proponha um plano de atuação, mas antes de construir a plataforma precisamos provar que o desenho funciona.

## What Changes

Esta change é um experimento (spike) em duas etapas. Ela não entrega a plataforma; entrega respostas.

**Etapa 1: dados sintéticos, cenário do IP.** Não há conta de cloud disponível agora, então a primeira etapa valida o modelo e o fluxo com dados gerados.

- Declarar a primeira versão da ontologia e dos padrões de investigação em arquivos versionados.
- Gerar dados sintéticos que seguem a ontologia: recursos em duas clouds, identidades, imagens, repositórios, histórico de IPs, achados, incidentes, riscos e uma planilha de BUs com as mesmas falhas da real (linhas sem correspondência, recursos sem dono).
- Subir Neo4j e Elasticsearch locais e carregar os dados, aplicando a cascata de dono e BU na carga.
- Implementar as três ferramentas centrais (`resolver_observavel`, `percorrer`, `buscar_fatos`) e percorrer **um cenário ponta a ponta**: a partir de um IP e de um horário, chegar em máquina, ambiente, cloud, código, identidade, achados e riscos (ATT&CK T1071).

**Etapa 2: dados reais.** Fica para quando houver uma conta de cloud.

- Rodar o Cartography contra uma conta AWS e medir a cobertura.
- Ligar o Elastic às integrações de Tenable Vulnerability Management e Snyk e testar o ID canônico.
- Percorrer o cenário de chave comprometida (T1078.004) com um incidente passado.

Perguntas que a etapa 1 responde:

1. A ontologia consegue expressar o cenário do IP sem tipos ou relações específicos de fornecedor?
2. A resolução de um IP com horário escolhe o recurso certo quando o IP foi reatribuído?
3. Um padrão de investigação declarado como dado é suficiente para guiar a travessia, sem código específico por cenário?
4. A divisão grafo para correlação e Elastic para fatos funciona, com o Elastic recebendo só filtros por ID?
5. A cascata de dono e BU resolve a maioria dos recursos e deixa visível o que não resolveu?

Perguntas que só a etapa 2 responde:

1. Quanto do ambiente o Cartography cobre, e o que falta.
2. Se o módulo Tenable do Cartography atende a algum dos dois produtos.
3. Se o ID de recurso do grafo bate com o dos ativos da Tenable e dos alertas do SecOps.
4. Se a cadeia Repo → Imagem → Pod → Cluster sai pronta ou precisa de complemento.
5. Se o cenário de chave comprometida pode ser respondido ponta a ponta com dados reais.

Fora do escopo desta change:

- O agente de IA e o servidor MCP. Na etapa 1 as ferramentas são chamadas por um comando de terminal, que produz um relatório determinístico.
- Adaptador do Tenable Cloud Security, do sistema interno de incidentes e do cadastro de riscos.
- Busca de incidentes parecidos por embeddings.
- Qualquer operação em produção: alta disponibilidade, controle de acesso, retenção.

## Capabilities

### New Capabilities

Nenhuma. O experimento não cria comportamento durável do sistema; o resultado é um relatório de descobertas que alimenta a próxima change. Por isso a change está marcada com `skip_specs: true`.

As capacidades que devem nascer das changes seguintes, se o experimento confirmar o desenho, são: ontologia e modelo canônico, resolução de entidades, grafo de topologia, armazenamento de fatos, padrões de investigação por técnica ATT&CK e ferramentas do agente.

### Modified Capabilities

Nenhuma.

## Impact

- **Infraestrutura local (temporária)**: Neo4j e Elasticsearch em Docker, com portas presas a `127.0.0.1`.
- **Etapa 1**: nenhum sistema externo é lido. Todos os dados são sintéticos e marcados como tal.
- **Etapa 2**: credencial somente leitura em uma conta AWS; chaves de API somente leitura de Tenable Vulnerability Management e Snyk. O grafo passa a concentrar inventário, permissões e donos, e o acesso deve ficar restrito ao time de segurança.
- **Sistemas que não mudam**: Google SecOps, Tenable e Snyk são apenas lidos, e só na etapa 2.
