# Dados sintéticos da etapa 1

Todos os dados desta etapa são inventados. Nenhum sistema real é lido. Os identificadores usam contas e projetos fictícios, domínios `exemplo.test` e CVEs no formato `CVE-0000-xxxxx`, que não existem.

## Como gerar

```bash
python3 -m sintetico.gerar
```

Os arquivos vão para `dados/sintetico/`, que está fora do git. A geração é determinística: a mesma semente (`SEMENTE` em `sintetico/gerar.py`) produz arquivos idênticos.

| Arquivo | Conteúdo |
|---|---|
| `grafo.json` | 122 nós e 152 relações, no modelo da ontologia (o inventário, que o Cartography daria) |
| `brutos/*.json` | as fontes no formato de origem: `snyk`, `tenable_vm`, `tenable_cs`, `inventario_computacao` e `fonte_x` |
| `gabarito_achados.json` | os 168 achados no formato canônico, para conferir que os adaptadores os reconstroem |
| `descoberta_gabarito.json` | o que a descoberta de ontologia deve propor e o que deve recusar |
| `incidentes.json` | 4 incidentes anteriores |
| `riscos.json` | 5 riscos cadastrados por BU |
| `planilha_bus.csv` | 10 linhas, no formato da planilha de BUs |
| `cenario.json` | o cenário do IP e o gabarito do que a investigação deve encontrar |

## Fontes brutas e adaptadores

Os achados não chegam prontos. Cada fonte é gravada como o fornecedor a entrega, e a carga a traduz para a ontologia pelo adaptador em `ontologia/adaptadores/<fonte>.yaml`.

| Fonte | Como identifica o alvo | Adaptador |
|---|---|---|
| `snyk` | `project.name` = `org-sintetica/api-checkout` | casa com a URL do `Repo` pela normalização `url_repo` |
| `tenable_vm` | `asset.cloud.instance_id` = `i-…` ou `asset.image.digest` = `registro/…@sha256:…` | casa pelo último trecho do ARN ou pelo digest |
| `tenable_cs` | `resource.id` com o ID do provedor | casa por ID exato |
| `inventario_computacao` | `compute_id` e `principal` | cria as arestas `USA_IDENTIDADE`, que saíram do `grafo.json` |
| `fonte_x` | campos de nome opaco (`hx_ref`, `dbx`, `nm`, `tier`, `cnt`) | não tem: é a fonte que a descoberta precisa entender |

A `fonte_x` registra conexões de workloads e de uma função para bancos, uma ligação que a ontologia não tem. O `hx_ref` é o ID do recurso em maiúsculas e só casa depois de passar para minúsculas. O `nm` é um nome curto que casa ao mesmo tempo com repositórios e com workloads.

## O que existe no ambiente inventado

- **Duas clouds.** Uma organização AWS com duas OUs e cinco contas, e uma organização GCP com uma pasta e três projetos.
- **27 recursos**: clusters, workloads, máquinas virtuais, funções, bancos e buckets.
- **Identidades**: uma por recurso de computação, duas pessoas com chave de acesso e uma role assumível que cruza contas.
- **Imagens e repositórios** para os workloads e a função.
- **Histórico de endereços**: os pods trocam de IP a cada 6 a 18 horas ao longo de quatro dias. Cada endereço é identificado pela rede e pelo IP (`vpc-pagamentos-prod/10.20.3.17`).

## Defeitos plantados de propósito

Os dados imitam os problemas que esperamos nos dados reais, para que as ferramentas sejam testadas contra eles.

| Defeito | Onde | O que testa |
|---|---|---|
| IP reatribuído | `10.20.3.17` passa por três workloads na mesma rede | resolução por horário |
| IP repetido entre redes | o mesmo `10.20.3.17` existe em um projeto GCP no mesmo horário | ambiguidade sem contexto de rede |
| Intervalo sem dono | cinco minutos em que ninguém tem o IP | resposta vazia em vez de palpite |
| Linha de planilha com nome antigo | `api-checkout-v1` em `pagamentos-prod` | lista de pendências |
| Linha de planilha com escopo inexistente | `marketing-prod` | lista de pendências |
| Atributo parcial | a pasta de dados tem BU mas não tem dono | herança por atributo |
| Conta fora das OUs | `sandbox-legado` só tem resposta no nível da organização | dono de último recurso |
| Projeto órfão | `synt-orfao` não tem resposta em nenhum nível | recurso sem dono |
| Dono direto que contraria o escopo | `api-gateway-compartilhado` | o mais específico vence |
| Imagem sem repositório | `worker-conciliacao` | repo desconhecido |
| Máquina virtual sem imagem | todas as VMs | elo Recurso → Repo fora de containers |
| IP de máquina repetido entre redes | as VMs usam a faixa `10.20.1.x`, e dois IPs aparecem em duas redes | IP sozinho não identifica a máquina nos dados da Tenable |
| Versão em produção atrás da correção | produção roda `1.8.2`, a falha crítica é corrigida na `1.9.0` | leitura do relatório |

## O cenário e o gabarito

`cenario.json` descreve o alerta: o IP `10.20.3.17` às 03:12 UTC de 20/11/2026, na conta `pagamentos-prod`. O campo `esperado` lista o que deve ser encontrado, e `armadilhas` lista os casos de erro.

O gabarito é calculado pelo gerador a partir do seu próprio plano, sem usar as ferramentas de investigação. É isso que permite comparar um com o outro nos testes.

## O que estes dados não provam

- **Casamento de IDs.** As fontes brutas imitam formatos de fornecedor, mas foram escritas sabendo o ID de cada entidade. O esforço real de resolução de entidades só aparece com fontes reais.
- **Cobertura do inventário.** Nada aqui diz o que o Cartography ou a Tenable de fato entregam.
- **Qualidade da planilha.** Os defeitos plantados são os que imaginamos; os reais podem ser outros.
- **Volume.** São 168 achados, contra o volume muito maior do ambiente real.
- **Histórico de endereços.** Aqui ele está no grafo. Com dados reais, deve vir dos logs do SecOps.
