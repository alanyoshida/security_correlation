# Cobertura do ATT&CK pela ontologia

<!-- Gerada de docs/attack-coverage/coverage.yaml por `python -m context.attack_coverage`. Não edite à mão. -->

Quanto da matriz **Enterprise, Cloud, IaaS** do MITRE ATT&CK (versão 20, lida em 2026-12-01 de https://attack.mitre.org/matrices/enterprise/cloud/iaas/) o grafo e os fatos que carregamos conseguem investigar. Os nomes das técnicas são do ATT&CK; a classificação e as notas são do projeto.

- **coberta:** o sinal que caracteriza a técnica está nos nossos dados;
- **só contexto:** o grafo responde quem, onde e o que alcança, mas o sinal está num dado que falta;
- **precisa de dados:** sem o dado que falta, o grafo quase não ajuda.

"Coberta" não quer dizer que já existe padrão de investigação: a coluna **Padrões** diz quais existem.

## Resumo

| Classificação | Técnicas da matriz |
|---|---|
| coberta | 7 |
| só contexto | 63 |
| precisa de dados | 31 |
| **total** | **101** |

Fora da matriz, com padrão: `T1071` (Application Layer Protocol).

## Por tática

Uma técnica que aparece em mais de uma tática conta em cada uma.

| Tática | Coberta | Só contexto | Precisa de dados | Total |
|---|---|---|---|---|
| Initial Access | 1 | 4 | 0 | 5 |
| Execution | 0 | 4 | 2 | 6 |
| Persistence | 0 | 13 | 2 | 15 |
| Privilege Escalation | 0 | 8 | 2 | 10 |
| Stealth | 0 | 4 | 1 | 5 |
| Defense Impairment | 0 | 11 | 3 | 14 |
| Credential Access | 1 | 8 | 10 | 19 |
| Discovery | 0 | 10 | 8 | 18 |
| Lateral Movement | 0 | 3 | 3 | 6 |
| Collection | 2 | 3 | 1 | 6 |
| Exfiltration | 1 | 1 | 0 | 2 |
| Impact | 2 | 14 | 2 | 18 |

## Dados que faltam

Quantas técnicas da matriz dependem de cada dado, e quantas ele destravaria sozinho (é o único que falta a elas). Serve para decidir qual fonte carregar primeiro.

| Dado | O que é | Dependem | Destravaria sozinho | Roadmap |
|---|---|---|---|---|
| `cloud_api_events` | Eventos de API do provedor (CloudTrail, Cloud Audit Logs, Activity Log) — quem chamou o quê, de onde e quando. | 59 | 41 | R9 |
| `auth_events` | Logins, MFA, emissão de tokens e eventos do provedor de identidade. | 22 | 14 | R9 |
| `host_telemetry` | Processos, comandos, arquivos e conexões locais nos hosts e containers (EDR, auditd, runtime de container). | 20 | 10 | R9 |
| `metrics` | Métricas de uso (CPU, rede) e de custo dos recursos. | 10 | 7 | R24 |
| `resource_config` | Configuração e histórico de configuração dos recursos (AWS Config, Asset Inventory) — logs ligados, gatilhos, snapshots, backups, regiões. | 6 | 0 | R23 |
| `identity_provider_config` | Configuração do provedor de identidade — MFA, acesso condicional, federação, chaves SSH. | 0 | 0 | R23 |

## Lacunas de modelo

Tipos ou relações que a ontologia não tem e que essas técnicas pediriam.

- gatilhos e regras de evento: `T1546`
- grupos de identidade: `T1069.003`
- tipo SecretStore: `T1555`, `T1555.006`

## Técnicas por tática

### Initial Access

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1190` | Exploit Public-Facing Application | coberta | `T1190`, `CAMINHO-ATAQUE` | EXPOSES, ROUTES_TO, RUNS_IMAGE, BUILT_FROM, AFFECTS | — | Recurso exposto à internet com achado crítico ou de exploit público no recurso, na imagem ou no código: é o que o CAMINHO-ATAQUE já marca como explorável. |
| `T1199` | Trusted Relationship | só contexto | `T1199` | CAN_ASSUME, ACCESSES, LOCATED_IN, CHILD_OF | `cloud_api_events` | O grafo mostra as identidades que assumem roles entre contas e o que alcançam; o uso dessa confiança por terceiros está nos eventos de API. |
| `T1078` | Valid Accounts | só contexto | `T1078`, `T1078.004`, `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, USES_IDENTITY | `auth_events`, `cloud_api_events` | Quem é a conta, suas credenciais e o que alcança vêm do grafo; o uso anômalo está nos logins e nas chamadas. |
| `T1078.001` | Default Accounts | só contexto | — | AUTHENTICATED_BY, LOCATED_IN, CHANGES | `auth_events` | A root de cada conta AWS e os administradores dos provedores são identidades com default_account e admin, e o MFA de cada uma está no grafo. O uso da conta está nos eventos de autenticação. |
| `T1078.004` | Cloud Accounts | só contexto | `T1078.004`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, LOCATED_IN | `auth_events`, `cloud_api_events` | O padrão T1078.004 segue a credencial até o que ela alcança; confirmar o uso indevido exige os eventos. |

### Execution

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1651` | Cloud Administration Command | só contexto | — | ACCESSES, USES_IDENTITY | `cloud_api_events` | O grafo mostra quais identidades têm acesso admin às máquinas; o comando rodado (SSM, Run Command) está nos eventos. |
| `T1059` | Command and Scripting Interpreter | precisa de dados | — | — | `host_telemetry`, `cloud_api_events` | A técnica-mãe é sobre interpretadores no host; a subtécnica de cloud é a T1059.009. |
| `T1059.009` | Cloud API | só contexto | — | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES | `cloud_api_events` | O que a identidade poderia fazer pela API vem do grafo; as chamadas feitas, dos eventos. |
| `T1648` | Serverless Execution | só contexto | — | USES_IDENTITY, ACCESSES, LOCATED_IN | `cloud_api_events` | Funções (Function) e a identidade delas estão no grafo; criação e invocação suspeitas, nos eventos. |
| `T1204` | User Execution | precisa de dados | — | — | `host_telemetry` | Depende de execução feita por uma pessoa num host. |
| `T1204.003` | Malicious Image | só contexto | `TRIAGEM-IMAGEM` | RUNS_IMAGE, BUILT_FROM, AFFECTS | `host_telemetry` | Onde a imagem roda, de qual código vem e os achados do scanner estão nos dados; uma imagem sem repositório de origem é suspeita. O comportamento malicioso em execução vem do runtime. |

### Persistence

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1078` | Valid Accounts | só contexto | `T1078`, `T1078.004`, `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, USES_IDENTITY | `auth_events`, `cloud_api_events` | Quem é a conta, suas credenciais e o que alcança vêm do grafo; o uso anômalo está nos logins e nas chamadas. |
| `T1078.001` | Default Accounts | só contexto | — | AUTHENTICATED_BY, LOCATED_IN, CHANGES | `auth_events` | A root de cada conta AWS e os administradores dos provedores são identidades com default_account e admin, e o MFA de cada uma está no grafo. O uso da conta está nos eventos de autenticação. |
| `T1078.004` | Cloud Accounts | só contexto | `T1078.004`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, LOCATED_IN | `auth_events`, `cloud_api_events` | O padrão T1078.004 segue a credencial até o que ela alcança; confirmar o uso indevido exige os eventos. |
| `T1098` | Account Manipulation | só contexto | — | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES | `cloud_api_events` | Credenciais e permissões novas aparecem no grafo como arestas com since recente entre duas cargas; quem fez a mudança está nos eventos. |
| `T1098.001` | Additional Cloud Credentials | só contexto | — | AUTHENTICATES_AS | `cloud_api_events` | Uma credencial nova de uma identidade aparece como AUTHENTICATES_AS com since recente. |
| `T1098.003` | Additional Cloud Roles | só contexto | — | CAN_ASSUME, ACCESSES | `cloud_api_events` | Um papel ou acesso novo aparece como CAN_ASSUME ou ACCESSES com since recente. |
| `T1098.004` | SSH Authorized Keys | precisa de dados | — | — | `host_telemetry`, `resource_config` | As chaves autorizadas ficam no host ou nos metadados da máquina. |
| `T1136` | Create Account | só contexto | — | LOCATED_IN, ACCESSES | `cloud_api_events` | Uma identidade nova aparece no inventário; quem a criou está nos eventos. |
| `T1136.003` | Cloud Account | só contexto | — | LOCATED_IN, ACCESSES, AUTHENTICATES_AS | `cloud_api_events` | Como na técnica-mãe, para contas e service accounts de cloud. |
| `T1546` | Event Triggered Execution | precisa de dados | — | — | `resource_config`, `cloud_api_events` | Os gatilhos (regras de evento, triggers de função) não estão na ontologia. |
| `T1525` | Implant Internal Image | só contexto | `TRIAGEM-IMAGEM` | RUNS_IMAGE, BUILT_FROM, AFFECTS | `cloud_api_events` | Uma imagem que roda sem BUILT_FROM para um repositório conhecido é o sinal mais forte que temos; o push no registro está nos eventos. |
| `T1556` | Modify Authentication Process | só contexto | — | AUTHENTICATED_BY, TRUSTS, APPLIES_TO, CHANGES | `auth_events` | O provedor de cada pessoa, a federação, as políticas e o histórico da configuração de identidade estão nos dados; o uso do processo alterado está nos eventos de autenticação. |
| `T1556.006` | Multi-Factor Authentication | só contexto | — | AUTHENTICATED_BY, APPLIES_TO, CHANGES | `auth_events` | Os métodos de MFA de cada pessoa e a troca deles estão no histórico de configuração, e as políticas que exigem MFA estão no grafo; se o login usou o método novo está nos eventos de autenticação. |
| `T1556.007` | Hybrid Identity | só contexto | — | TRUSTS, CHANGES | `auth_events` | A federação do provedor de nuvem com o diretório local (Entra com o AD FS) é uma aresta TRUSTS, e a mudança dela está no histórico de configuração. Quem mudou e os logins pela federação estão nos eventos do provedor. |
| `T1556.009` | Conditional Access Policies | só contexto | — | APPLIES_TO, DEFINED_IN, CHANGES | `auth_events` | As políticas de acesso condicional são nós, com quem cada uma cobre e exclui e o período; uma exclusão ou uma política desligada está no histórico de configuração. Quem mudou está nos eventos do provedor. |

### Privilege Escalation

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1078` | Valid Accounts | só contexto | `T1078`, `T1078.004`, `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, USES_IDENTITY | `auth_events`, `cloud_api_events` | Quem é a conta, suas credenciais e o que alcança vêm do grafo; o uso anômalo está nos logins e nas chamadas. |
| `T1078.001` | Default Accounts | só contexto | — | AUTHENTICATED_BY, LOCATED_IN, CHANGES | `auth_events` | A root de cada conta AWS e os administradores dos provedores são identidades com default_account e admin, e o MFA de cada uma está no grafo. O uso da conta está nos eventos de autenticação. |
| `T1078.004` | Cloud Accounts | só contexto | `T1078.004`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, LOCATED_IN | `auth_events`, `cloud_api_events` | O padrão T1078.004 segue a credencial até o que ela alcança; confirmar o uso indevido exige os eventos. |
| `T1098` | Account Manipulation | só contexto | — | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES | `cloud_api_events` | Credenciais e permissões novas aparecem no grafo como arestas com since recente entre duas cargas; quem fez a mudança está nos eventos. |
| `T1098.001` | Additional Cloud Credentials | só contexto | — | AUTHENTICATES_AS | `cloud_api_events` | Uma credencial nova de uma identidade aparece como AUTHENTICATES_AS com since recente. |
| `T1098.003` | Additional Cloud Roles | só contexto | — | CAN_ASSUME, ACCESSES | `cloud_api_events` | Um papel ou acesso novo aparece como CAN_ASSUME ou ACCESSES com since recente. |
| `T1098.004` | SSH Authorized Keys | precisa de dados | — | — | `host_telemetry`, `resource_config` | As chaves autorizadas ficam no host ou nos metadados da máquina. |
| `T1546` | Event Triggered Execution | precisa de dados | — | — | `resource_config`, `cloud_api_events` | Os gatilhos (regras de evento, triggers de função) não estão na ontologia. |
| `T1548` | Abuse Elevation Control Mechanism | só contexto | — | CAN_ASSUME, ACCESSES | `cloud_api_events` | As cadeias de CAN_ASSUME mostram até onde uma identidade pode subir. |
| `T1548.005` | Temporary Elevated Cloud Access | só contexto | — | CAN_ASSUME, ACCESSES | `cloud_api_events` | Quem pode assumir quem, e o alcance de cada role, vêm do grafo; a elevação feita está nos eventos. |

### Stealth

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1078` | Valid Accounts | só contexto | `T1078`, `T1078.004`, `TRIAGEM-IDENTIDADE`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, USES_IDENTITY | `auth_events`, `cloud_api_events` | Quem é a conta, suas credenciais e o que alcança vêm do grafo; o uso anômalo está nos logins e nas chamadas. |
| `T1078.001` | Default Accounts | só contexto | — | AUTHENTICATED_BY, LOCATED_IN, CHANGES | `auth_events` | A root de cada conta AWS e os administradores dos provedores são identidades com default_account e admin, e o MFA de cada uma está no grafo. O uso da conta está nos eventos de autenticação. |
| `T1078.004` | Cloud Accounts | só contexto | `T1078.004`, `TRIAGEM-CREDENCIAL` | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES, LOCATED_IN | `auth_events`, `cloud_api_events` | O padrão T1078.004 segue a credencial até o que ela alcança; confirmar o uso indevido exige os eventos. |
| `T1211` | Exploitation for Stealth | precisa de dados | — | — | `host_telemetry`, `cloud_api_events` | Achados nas ferramentas de segurança ajudariam, mas elas não estão no inventário. |
| `T1535` | Unused/Unsupported Cloud Regions | só contexto | — | LOCATED_IN, CHANGES | `cloud_api_events` | A região é atributo do recurso e vem no fato da criação; um recurso numa região que a organização não usa aparece no inventário. Quem criou está nos eventos. |

### Defense Impairment

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1556` | Modify Authentication Process | só contexto | — | AUTHENTICATED_BY, TRUSTS, APPLIES_TO, CHANGES | `auth_events` | O provedor de cada pessoa, a federação, as políticas e o histórico da configuração de identidade estão nos dados; o uso do processo alterado está nos eventos de autenticação. |
| `T1556.006` | Multi-Factor Authentication | só contexto | — | AUTHENTICATED_BY, APPLIES_TO, CHANGES | `auth_events` | Os métodos de MFA de cada pessoa e a troca deles estão no histórico de configuração, e as políticas que exigem MFA estão no grafo; se o login usou o método novo está nos eventos de autenticação. |
| `T1556.007` | Hybrid Identity | só contexto | — | TRUSTS, CHANGES | `auth_events` | A federação do provedor de nuvem com o diretório local (Entra com o AD FS) é uma aresta TRUSTS, e a mudança dela está no histórico de configuração. Quem mudou e os logins pela federação estão nos eventos do provedor. |
| `T1556.009` | Conditional Access Policies | só contexto | — | APPLIES_TO, DEFINED_IN, CHANGES | `auth_events` | As políticas de acesso condicional são nós, com quem cada uma cobre e exclui e o período; uma exclusão ou uma política desligada está no histórico de configuração. Quem mudou está nos eventos do provedor. |
| `T1685` | Disable or Modify Tools | precisa de dados | — | — | `resource_config`, `cloud_api_events` | As ferramentas de segurança e o estado delas não estão na ontologia. |
| `T1685.002` | Disable or Modify Cloud Log | só contexto | — | CHANGES | `cloud_api_events` | O histórico de configuração mostra os logs desligados, com o valor de antes e o de depois; quem desligou está nos eventos. |
| `T1687` | Exploitation for Defense Impairment | precisa de dados | — | — | `host_telemetry`, `cloud_api_events` | Como a T1211. |
| `T1578` | Modify Cloud Compute Infrastructure | só contexto | — | LOCATED_IN, USES_IDENTITY, ACCESSES, CHANGES | `cloud_api_events` | Mudanças no inventário de computação aparecem no grafo pelos períodos das arestas e no histórico de configuração; o autor está nos eventos. |
| `T1578.001` | Create Snapshot | só contexto | — | SNAPSHOT_OF, LOCATED_IN, CHANGES | `cloud_api_events` | O snapshot é um nó ligado ao recurso que copia, e o compartilhamento com outra conta está no histórico de configuração; quem criou está nos eventos. |
| `T1578.002` | Create Cloud Instance | só contexto | — | LOCATED_IN, USES_IDENTITY, ACCESSES | `cloud_api_events` | Uma máquina nova aparece no inventário, com a identidade e o alcance dela. |
| `T1578.003` | Delete Cloud Instance | só contexto | — | LOCATED_IN, HAS_ADDRESS | `cloud_api_events` | Uma máquina que some do inventário fecha as arestas (until); o grafo ainda responde o que ela era e o que alcançava. |
| `T1578.004` | Revert Cloud Instance | só contexto | — | SNAPSHOT_OF, CHANGES | `cloud_api_events` | Os snapshots do recurso e o histórico de configuração mostram de onde ele pode ter voltado; a restauração em si está nos eventos. |
| `T1578.005` | Modify Cloud Compute Configurations | precisa de dados | — | — | `resource_config`, `cloud_api_events` | Cotas e configurações da conta não estão na ontologia. |
| `T1666` | Modify Cloud Resource Hierarchy | só contexto | — | CHILD_OF, LOCATED_IN | `cloud_api_events` | CHILD_OF tem período: uma conta que muda de OU ou sai da organização aparece entre duas cargas; quem mudou está nos eventos. |

### Credential Access

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1556` | Modify Authentication Process | só contexto | — | AUTHENTICATED_BY, TRUSTS, APPLIES_TO, CHANGES | `auth_events` | O provedor de cada pessoa, a federação, as políticas e o histórico da configuração de identidade estão nos dados; o uso do processo alterado está nos eventos de autenticação. |
| `T1556.006` | Multi-Factor Authentication | só contexto | — | AUTHENTICATED_BY, APPLIES_TO, CHANGES | `auth_events` | Os métodos de MFA de cada pessoa e a troca deles estão no histórico de configuração, e as políticas que exigem MFA estão no grafo; se o login usou o método novo está nos eventos de autenticação. |
| `T1556.007` | Hybrid Identity | só contexto | — | TRUSTS, CHANGES | `auth_events` | A federação do provedor de nuvem com o diretório local (Entra com o AD FS) é uma aresta TRUSTS, e a mudança dela está no histórico de configuração. Quem mudou e os logins pela federação estão nos eventos do provedor. |
| `T1556.009` | Conditional Access Policies | só contexto | — | APPLIES_TO, DEFINED_IN, CHANGES | `auth_events` | As políticas de acesso condicional são nós, com quem cada uma cobre e exclui e o período; uma exclusão ou uma política desligada está no histórico de configuração. Quem mudou está nos eventos do provedor. |
| `T1110` | Brute Force | precisa de dados | — | — | `auth_events` | Tentativas de login estão nos eventos de autenticação. |
| `T1110.001` | Password Guessing | precisa de dados | — | — | `auth_events` | Como a técnica-mãe. |
| `T1110.003` | Password Spraying | precisa de dados | — | — | `auth_events` | Como a técnica-mãe. |
| `T1110.004` | Credential Stuffing | precisa de dados | — | — | `auth_events` | Como a técnica-mãe. |
| `T1555` | Credentials from Password Stores | precisa de dados | — | — | `cloud_api_events` | Cofres de segredo não são um tipo da ontologia; com o tipo, ACCESSES diria quem pode ler cada cofre. |
| `T1555.006` | Cloud Secrets Management Stores | precisa de dados | — | — | `cloud_api_events` | Como a técnica-mãe. |
| `T1606` | Forge Web Credentials | só contexto | — | TRUSTS, CHANGES | `auth_events` | Quem confia em quem e as mudanças da federação estão nos dados; a credencial forjada aparece nos eventos de autenticação. |
| `T1606.001` | Web Cookies | precisa de dados | — | — | `auth_events` | Como a técnica-mãe. |
| `T1606.002` | SAML Tokens | só contexto | — | TRUSTS, CHANGES | `auth_events` | Um provedor SAML novo numa conta e um certificado novo na federação estão no grafo e no histórico de configuração; o token forjado está nos eventos de autenticação. |
| `T1621` | Multi-Factor Authentication Request Generation | precisa de dados | — | — | `auth_events` | Pedidos de MFA estão nos eventos de autenticação. |
| `T1040` | Network Sniffing | precisa de dados | — | — | `resource_config`, `host_telemetry` | Espelhamento de tráfego e captura no host não estão nos dados. |
| `T1528` | Steal Application Access Token | precisa de dados | — | — | `auth_events`, `cloud_api_events` | Consentimentos e tokens de aplicação não estão na ontologia. |
| `T1552` | Unsecured Credentials | só contexto | — | AFFECTS, AUTHENTICATES_AS, INVOLVES | `host_telemetry` | Achados de segredo e incidentes de credencial exposta estão nos fatos; credenciais em memória ou no host, não. |
| `T1552.001` | Credentials In Files | coberta | `T1552.001` | AFFECTS, BUILT_FROM, RUNS_IMAGE, INVOLVES | — | Achados de segredo no código ou na imagem (SAST, scanner de imagem) e incidentes de credencial exposta são o sinal; o grafo diz onde o código roda e o que a identidade alcança. |
| `T1552.005` | Cloud Instance Metadata API | só contexto | `T1552.005` | EXPOSES, ROUTES_TO, AFFECTS, USES_IDENTITY, ACCESSES | `resource_config`, `cloud_api_events` | Recurso exposto com achado de SSRF e o alcance da identidade dele vêm dos dados; a configuração do serviço de metadados (IMDSv2) e o uso da credencial de fora, não. |

### Discovery

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1040` | Network Sniffing | precisa de dados | — | — | `resource_config`, `host_telemetry` | Espelhamento de tráfego e captura no host não estão nos dados. |
| `T1087` | Account Discovery | só contexto | — | ACCESSES, CAN_ASSUME | `cloud_api_events` | O grafo diz o que a identidade poderia listar; a listagem feita, os eventos. |
| `T1087.004` | Cloud Account | só contexto | — | ACCESSES, CAN_ASSUME | `cloud_api_events` | Como a técnica-mãe. |
| `T1580` | Cloud Infrastructure Discovery | só contexto | — | ACCESSES, CAN_ASSUME, LOCATED_IN | `cloud_api_events` | Como a T1087. |
| `T1538` | Cloud Service Dashboard | precisa de dados | — | — | `auth_events`, `cloud_api_events` | O acesso ao console está nos eventos de autenticação. |
| `T1526` | Cloud Service Discovery | só contexto | — | ACCESSES, CAN_ASSUME | `cloud_api_events` | Como a T1087. |
| `T1619` | Cloud Storage Object Discovery | só contexto | — | ACCESSES, CAN_ASSUME, EXPOSES, TOUCHES, PERFORMED_BY | `cloud_api_events` | Quem alcança cada bucket e quais estão expostos vêm do grafo; as listagens de objetos, dos logs de acesso; a listagem dos buckets, dos eventos. |
| `T1680` | Local Storage Discovery | precisa de dados | — | — | `host_telemetry` | Acontece dentro da máquina. |
| `T1654` | Log Enumeration | só contexto | — | ACCESSES, CAN_ASSUME, TOUCHES, PERFORMED_BY | `cloud_api_events` | O grafo diz quem alcança os buckets de log (como os logs-centralizados), e os logs de acesso dizem quem os leu; consultas às trilhas de auditoria estão nos eventos. |
| `T1046` | Network Service Discovery | só contexto | — | CONNECTS_TO, FLOWS_FROM | `host_telemetry` | Varredura aparece nos fluxos como muitas portas ou destinos a partir de um recurso; tentativas recusadas e varredura local, não. |
| `T1201` | Password Policy Discovery | só contexto | — | CHANGES | `cloud_api_events` | A política de senha de cada provedor e de cada conta está nos dados; a leitura dela, que é a técnica, está nos eventos de API. |
| `T1069` | Permission Groups Discovery | só contexto | — | ACCESSES, CAN_ASSUME | `cloud_api_events` | Como a T1087. |
| `T1069.003` | Cloud Groups | só contexto | — | ACCESSES, CAN_ASSUME | `cloud_api_events` | Grupos de identidade não são um tipo; a pertença a grupo seria uma relação nova. |
| `T1518` | Software Discovery | precisa de dados | — | — | `host_telemetry` | Acontece dentro da máquina. |
| `T1518.001` | Security Software Discovery | precisa de dados | — | — | `host_telemetry`, `cloud_api_events` | Como a técnica-mãe, e consultas aos serviços de segurança da cloud. |
| `T1082` | System Information Discovery | precisa de dados | — | — | `host_telemetry` | Acontece dentro da máquina. |
| `T1614` | System Location Discovery | precisa de dados | — | — | `host_telemetry` | Acontece dentro da máquina (por exemplo, consulta ao serviço de metadados). |
| `T1049` | System Network Connections Discovery | precisa de dados | — | — | `host_telemetry` | Acontece dentro da máquina. |

### Lateral Movement

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1021` | Remote Services | só contexto | `T1021`, `CAMINHO-ATAQUE` | CONNECTS_TO, FLOWS_FROM, USES_IDENTITY, ACCESSES | `auth_events`, `host_telemetry` | Conexões entre recursos internos, com a porta, vêm dos fluxos, e o salto lateral do CAMINHO-ATAQUE as usa; o login no serviço remoto, não. |
| `T1021.007` | Cloud Services | só contexto | — | AUTHENTICATES_AS, CAN_ASSUME, ACCESSES | `auth_events`, `cloud_api_events` | O que a identidade alcança vem do grafo; o login nos serviços, dos eventos. |
| `T1021.008` | Direct Cloud VM Connections | só contexto | — | ACCESSES, USES_IDENTITY | `cloud_api_events` | Quem tem acesso admin às máquinas vem do grafo; a conexão pelo console serial ou pelo Instance Connect, dos eventos. |
| `T1550` | Use Alternate Authentication Material | precisa de dados | — | — | `auth_events`, `cloud_api_events` | Uso de tokens e cookies roubados está nos eventos. |
| `T1550.001` | Application Access Token | precisa de dados | — | — | `auth_events`, `cloud_api_events` | Como a técnica-mãe. |
| `T1550.004` | Web Session Cookie | precisa de dados | — | — | `auth_events` | Como a técnica-mãe. |

### Collection

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1119` | Automated Collection | só contexto | — | ACCESSES, TOUCHES, PERFORMED_BY | `cloud_api_events`, `host_telemetry` | Leituras em massa de buckets e bancos estão nos logs de acesso; a coleta dentro das máquinas e pela API, na telemetria e nos eventos. |
| `T1530` | Data from Cloud Storage | coberta | `T1530`, `CAMINHO-ATAQUE` | ACCESSES, CAN_ASSUME, EXPOSES, AFFECTS, DESIGNATES, TOUCHES, PERFORMED_BY | — | Quem alcança cada bucket e banco, os expostos direto, os achados de postura (bucket público) e os potes de ouro vêm do grafo; as leituras feitas, com quem leu, vêm dos logs de acesso (fatos DataAccess, só no Elasticsearch). |
| `T1213` | Data from Information Repositories | só contexto | — | ACCESSES, CAN_ASSUME, TOUCHES, PERFORMED_BY | `cloud_api_events` | Nos bancos (T1213.006) as consultas vêm da auditoria carregada; outros repositórios (wikis, documentos compartilhados) não são carregados, e o acesso a eles estaria nos eventos. |
| `T1213.006` | Databases | coberta | — | ACCESSES, CAN_ASSUME, DESIGNATES, TOUCHES, PERFORMED_BY | — | Quem alcança cada banco, com o nível de acesso, vem do grafo; as consultas feitas, com quem consultou, da auditoria do banco (fatos DataAccess). |
| `T1074` | Data Staged | precisa de dados | — | — | `host_telemetry` | A preparação dos dados acontece no host ou em buckets, e aparece nos logs. |
| `T1074.002` | Remote Data Staging | só contexto | — | ACCESSES, TOUCHES, PERFORMED_BY | `cloud_api_events` | Escritas incomuns num bucket de passagem estão nos logs de acesso; a criação do bucket ou da máquina, nos eventos. |

### Exfiltration

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1048` | Exfiltration Over Alternative Protocol | coberta | `T1048` | CONNECTS_TO, FLOWS_FROM, HAS_ADDRESS | — | Os fluxos para destinos externos trazem porta, protocolo e volume (bytes) por recurso e horário: o sinal da saída de dados está nos fatos. |
| `T1537` | Transfer Data to Cloud Account | só contexto | — | ACCESSES, CAN_ASSUME, LOCATED_IN, CHILD_OF, TOUCHES, PERFORMED_BY | `cloud_api_events` | Acessos e roles entre contas, e se a outra conta é da organização, vêm do grafo; as leituras, dos logs de acesso; a cópia para fora ou o compartilhamento, dos eventos. |

### Impact

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1531` | Account Access Removal | só contexto | — | ACCESSES, CAN_ASSUME, AUTHENTICATES_AS | `cloud_api_events` | Credenciais que somem aparecem com until; quem as removeu está nos eventos. |
| `T1485` | Data Destruction | só contexto | `T1485` | ACCESSES, DESIGNATES, TOUCHES, PERFORMED_BY | `cloud_api_events` | Quem tem acesso de escrita ou admin aos dados, e aos potes de ouro, vem do grafo; as exclusões de objetos e de linhas, dos logs de acesso; apagar o bucket ou o banco inteiro, dos eventos de API. |
| `T1485.001` | Lifecycle-Triggered Deletion | só contexto | — | CHANGES | `cloud_api_events` | A regra de ciclo de vida que apaga os objetos está no histórico de configuração do bucket; quem a criou está nos eventos. |
| `T1486` | Data Encrypted for Impact | só contexto | — | ACCESSES, DESIGNATES, TOUCHES, PERFORMED_BY | `cloud_api_events` | As regravações dos objetos estão nos logs de acesso; o uso das chaves de criptografia, nos eventos. |
| `T1491` | Defacement | coberta | — | EXPOSES, ROUTES_TO, ACCESSES, TOUCHES, PERFORMED_BY | — | Como a T1491.002. |
| `T1491.002` | External Defacement | coberta | — | EXPOSES, ROUTES_TO, ACCESSES, TOUCHES, PERFORMED_BY | — | O que está exposto e quem pode escrever no conteúdo publicado vêm do grafo; as escritas feitas, dos logs de acesso. |
| `T1499` | Endpoint Denial of Service | só contexto | — | EXPOSES, ROUTES_TO, FLOWS_FROM | `metrics` | O que está exposto e os fluxos de entrada vêm dos dados; a saturação, das métricas. |
| `T1499.002` | Service Exhaustion Flood | só contexto | — | EXPOSES, ROUTES_TO, FLOWS_FROM | `metrics` | Como a técnica-mãe. |
| `T1499.003` | Application Exhaustion Flood | só contexto | — | EXPOSES, ROUTES_TO, FLOWS_FROM | `metrics` | Como a técnica-mãe. |
| `T1499.004` | Application or System Exploitation | só contexto | — | EXPOSES, ROUTES_TO, AFFECTS | `metrics`, `host_telemetry` | Recurso exposto com achado que derruba o serviço vem dos dados; a queda, das métricas. |
| `T1490` | Inhibit System Recovery | só contexto | — | BACKUP_OF, SNAPSHOT_OF, CHANGES | `cloud_api_events` | Os backups e snapshots são nós com o período de vida; um backup apagado ou a retenção zerada aparecem no histórico de configuração. Quem fez está nos eventos. |
| `T1498` | Network Denial of Service | só contexto | — | EXPOSES, FLOWS_FROM, CONNECTS_TO | `metrics` | Como a T1499. |
| `T1498.001` | Direct Network Flood | só contexto | — | EXPOSES, FLOWS_FROM, CONNECTS_TO | `metrics` | Como a técnica-mãe. |
| `T1498.002` | Reflection Amplification | só contexto | — | EXPOSES, FLOWS_FROM, CONNECTS_TO | `metrics` | Como a técnica-mãe. |
| `T1496` | Resource Hijacking | precisa de dados | — | — | `metrics`, `cloud_api_events` | Uso indevido de recursos aparece no consumo e no custo. |
| `T1496.001` | Compute Hijacking | precisa de dados | — | — | `metrics`, `cloud_api_events`, `host_telemetry` | Mineração aparece no uso de CPU e no custo. |
| `T1496.002` | Bandwidth Hijacking | só contexto | — | CONNECTS_TO, FLOWS_FROM | `metrics` | O volume de saída por recurso e destino vem dos fluxos; o consumo total e o custo, das métricas. |
| `T1489` | Service Stop | só contexto | — | ACCESSES, USES_IDENTITY | `cloud_api_events` | Quem tem acesso admin aos recursos vem do grafo; a parada, dos eventos. |

### Command and Control

| ID | Técnica | Classificação | Padrões | Relações | Falta | Nota |
|---|---|---|---|---|---|---|
| `T1071` | Application Layer Protocol (fora da matriz) | coberta | `T1071`, `TRIAGEM-IP` | HAS_ADDRESS, CONNECTS_TO, FLOWS_FROM, USES_IDENTITY, ACCESSES | — | Fora da matriz IaaS (Comando e Controle). Os fluxos para o destino externo, no horário do alerta, e o contexto do recurso vêm dos dados. |
