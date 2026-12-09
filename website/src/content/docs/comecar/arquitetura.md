---
title: Arquitetura
description: O caminho dos dados, da fonte bruta até a resposta do agente, e por que a estrutura fica no Neo4j e os eventos no Elasticsearch.
---

<figure class="arch">
<svg viewBox="0 0 860 400" role="img" aria-label="As fontes passam pelos adaptadores COGL e são carregadas no Neo4j (estrutura) e no Elasticsearch (fatos). As ferramentas de leitura consultam os dois e o Google SecOps ao vivo, e servem ao portal, ao agente e ao servidor MCP.">
  <defs>
    <marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0 L10 5 L0 10 z" fill="currentColor"/>
    </marker>
  </defs>
  <g fill="none" stroke="currentColor" stroke-width="1.4" font-size="13" text-anchor="middle">
    <!-- sources -->
    <text x="90" y="28" fill="currentColor" stroke="none" font-weight="700" font-size="12" letter-spacing="1.5">FONTES</text>
    <rect x="20" y="44" width="140" height="40" rx="8"/><text x="90" y="69" fill="currentColor" stroke="none">Cartography</text>
    <rect x="20" y="94" width="140" height="40" rx="8"/><text x="90" y="119" fill="currentColor" stroke="none">Tenable · Snyk</text>
    <rect x="20" y="144" width="140" height="40" rx="8"/><text x="90" y="169" fill="currentColor" stroke="none">Planilha de BUs</text>
    <rect x="20" y="194" width="140" height="40" rx="8"/><text x="90" y="219" fill="currentColor" stroke="none">Flow logs</text>
    <rect x="20" y="244" width="140" height="40" rx="8"/><text x="90" y="269" fill="currentColor" stroke="none">CloudTrail · auditoria</text>
    <!-- adapters -->
    <path d="M160 164 H214" marker-end="url(#a)"/>
    <rect x="218" y="114" width="150" height="100" rx="10" stroke="#22b8d6" stroke-width="2"/>
    <text x="293" y="150" fill="currentColor" stroke="none" font-weight="700">Adaptadores</text>
    <text x="293" y="170" fill="currentColor" stroke="none" font-size="12">COGL, um por fonte</text>
    <text x="293" y="190" fill="currentColor" stroke="none" font-size="12">IDs canônicos</text>
    <text x="293" y="306" fill="currentColor" stroke="none" font-size="12">descoberta propõe,</text>
    <text x="293" y="322" fill="currentColor" stroke="none" font-size="12">pessoa aprova</text>
    <path d="M293 290 V218" stroke-dasharray="4 4" marker-end="url(#a)"/>
    <!-- stores -->
    <path d="M368 140 L430 104" marker-end="url(#a)"/>
    <text x="392" y="110" fill="currentColor" stroke="none" font-size="11">arestas</text>
    <path d="M368 190 L430 226" marker-end="url(#a)"/>
    <text x="392" y="228" fill="currentColor" stroke="none" font-size="11">fatos</text>
    <rect x="434" y="64" width="170" height="70" rx="10"/>
    <text x="519" y="94" fill="currentColor" stroke="none" font-weight="700">Neo4j</text>
    <text x="519" y="114" fill="currentColor" stroke="none" font-size="12">estrutura · quem pode</text>
    <rect x="434" y="194" width="170" height="70" rx="10"/>
    <text x="519" y="224" fill="currentColor" stroke="none" font-weight="700">Elasticsearch</text>
    <text x="519" y="244" fill="currentColor" stroke="none" font-size="12">fatos · quem de fato</text>
    <rect x="434" y="300" width="170" height="60" rx="10" stroke-dasharray="5 4"/>
    <text x="519" y="326" fill="currentColor" stroke="none" font-weight="700">Google SecOps</text>
    <text x="519" y="344" fill="currentColor" stroke="none" font-size="12">consultado ao vivo</text>
    <!-- tools -->
    <rect x="660" y="130" width="180" height="90" rx="10" stroke="#a78bfa" stroke-width="2"/>
    <text x="750" y="160" fill="currentColor" stroke="none" font-weight="700">Ferramentas de leitura</text>
    <text x="750" y="180" fill="currentColor" stroke="none" font-size="12">resolver · percorrer</text>
    <text x="750" y="198" fill="currentColor" stroke="none" font-size="12">buscar fatos · caminhos</text>
    <path d="M656 158 L604 104" marker-start="url(#a)"/>
    <text x="640" y="118" fill="currentColor" stroke="none" font-size="11">Cypher</text>
    <path d="M656 196 L604 226" marker-start="url(#a)"/>
    <text x="644" y="228" fill="currentColor" stroke="none" font-size="11">por ID</text>
    <path d="M700 220 L604 322" stroke-dasharray="4 4" marker-start="url(#a)"/>
    <!-- consumers -->
    <path d="M750 130 V82"/>
    <rect x="660" y="30" width="56" height="48" rx="8"/><text x="688" y="59" fill="currentColor" stroke="none" font-size="12">Portal</text>
    <rect x="722" y="30" width="56" height="48" rx="8"/><text x="750" y="59" fill="currentColor" stroke="none" font-size="12">Agente</text>
    <rect x="784" y="30" width="56" height="48" rx="8"/><text x="812" y="59" fill="currentColor" stroke="none" font-size="12">MCP</text>
  </g>
</svg>
<figcaption>As fontes passam pelos adaptadores da COGL. A estrutura vai para o Neo4j, e os fatos vão para o Elasticsearch, ligados ao grafo pelo ID. As ferramentas de leitura consultam os dois armazenamentos e o SecOps ao vivo, e atendem o portal, o agente e o servidor MCP.</figcaption>
</figure>

## Em detalhe

```mermaid
flowchart TB
    subgraph fontes["Fontes de segurança"]
        direction LR
        inv["Inventário de cloud"]
        vm["Tenable VM e CS"]
        snyk["Snyk"]
        logs["Logs de acesso a dados"]
        flows["Fluxos de rede"]
    end

    subgraph carga["Carga"]
        direction LR
        raw[("raw-&lt;fonte&gt;")]
        ad["Adaptadores COGL"]
        pend["Pendências"]
        raw --> ad -- "sem entidade" --> pend
    end

    subgraph governanca["Governança da ontologia"]
        direction LR
        disc["Descoberta"] --> prop["Propostas<br/>teste e casos"] -- "aprovada" --> ont["Ontologia COGL"]
    end

    subgraph dados["Armazenamentos"]
        direction LR
        neo[("Neo4j<br/>estrutura e permissão")]
        es[("Elasticsearch<br/>fatos")]
        secops[("Google SecOps<br/>eventos ao vivo")]
    end

    tools["Ferramentas de leitura<br/>resolve_observable · traverse · search_facts"]

    subgraph uso["Quem usa"]
        direction LR
        portal["Portal<br/>FastAPI + React"]
        agent["Agentes Claude"]
        mcp["Servidor MCP"]
    end

    fontes --> raw
    raw -.-> disc
    ont -. "define" .-> ad
    ad -- "entidades e relações" --> neo
    ad -- "fatos com alvo e ator" --> es
    neo --> tools
    es --> tools
    secops --> tools
    tools --> portal
    tools --> agent
    tools --> mcp
```

A descoberta lê as fontes brutas e propõe mudanças na ontologia: um campo novo mapeado, uma relação nova, uma regra. Uma proposta só vale depois de posta em teste, conferida pelos casos e aprovada.

## Carga

Cada fonte bruta vai para um índice `raw-<fonte>` no Elasticsearch. As fontes que têm adaptador em `ontology/adapters/` passam por ele:

1. **Entidades:** cada campo que é um ID é normalizado e resolvido para uma entidade do grafo, usando o tipo, a chave e o escopo quando o nome se repete entre contas.
2. **Fato:** o documento vira um fato com um **alvo** (`context.target`) e, nos logs de evento, também um **ator** (`context.actor`).
3. **Relações:** as regras de relação do adaptador criam arestas no Neo4j, deduplicadas por par.
4. **Pendências:** um valor que não corresponde a nada no grafo fica nas pendências com a fonte, o campo e o valor. Ele não é descartado em silêncio.

A carga termina com `"consistent": true` quando as contagens do Neo4j e do Elasticsearch batem com as dos arquivos.

## Onde cada coisa fica

O **Neo4j** guarda o que muda pouco e define o alcance: recursos, identidades, escopos, repositórios, imagens, unidades de negócio, a exposição à internet e as permissões efetivas (`ACCESSES`). O **Elasticsearch** guarda o que chega o tempo todo e em volume: achados, incidentes, riscos, fluxos de rede e acessos a dados.

A diferença importa para o significado, e não só para o volume. `ACCESSES` diz que uma identidade *pode* ler um bucket, e os padrões e os caminhos de ataque percorrem essa relação como permissão. Um acesso visto no log diz que ela *leu*. Se os dois virassem a mesma aresta, um acesso indevido apareceria nos caminhos como se fosse uma permissão concedida. Por isso o acesso fica no Elasticsearch, como fato `DataAccess`, e é buscado pela relação `TOUCHES` (pelo recurso) ou `PERFORMED_BY` (pela identidade), numa janela antes do instante da investigação.

## Investigação

Uma investigação segue um **padrão**, escrito em COGL para cada técnica do ATT&CK ou para cada tipo de observável na triagem:

1. **Partida:** `resolve_observable` acha a entidade de onde partir. Um IP é resolvido pela rede e pelo instante, porque o mesmo IP privado existe em mais de uma rede e muda de dono.
2. **Saltos:** `traverse` percorre o grafo salto a salto, só pelas arestas válidas no instante da investigação.
3. **Fatos:** `search_facts` busca os fatos de cada grupo do padrão pelos IDs alcançados, com limite, total e, quando o grupo pede, janela de tempo.
4. **Resposta:** o agente monta o plano citando a fonte de cada fato. A investigação pode ser salva como um **caso** e repetida depois como teste.

```mermaid
sequenceDiagram
    actor A as Analista
    participant P as Portal ou cliente MCP
    participant G as Agente (Claude)
    participant T as Ferramentas de leitura
    participant N as Neo4j
    participant E as Elasticsearch

    A->>P: alerta: observável e instante
    P->>G: pergunta
    G->>T: list_patterns
    G->>T: resolve_observable(IP, rede, instante)
    T->>N: entidade dona do IP naquele instante
    G->>T: traverse(padrão, entidade, instante)
    T->>N: saltos só por arestas válidas no instante
    G->>T: search_facts(IDs alcançados, grupo)
    T->>E: fatos com limite, total e janela
    G-->>P: plano citando a fonte de cada fato
    P->>P: confere cada ID citado contra as respostas
    P-->>A: resposta, evidência e grafo
```

## Segurança

- Os serviços escutam só em `127.0.0.1`, e as senhas ficam no `.env`, fora do git.
- O portal usa o Keycloak, com três papéis: `reader`, `tester` e `approver`.
- O Cypher do agente passa por uma verificação que só aceita leitura, e cada chamada fica na trilha de auditoria.
- As ferramentas do agente recusam argumentos desconhecidos e sempre limitam o resultado.
