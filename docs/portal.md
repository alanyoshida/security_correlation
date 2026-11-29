# Portal da ontologia

Portal web para ver o grafo e a ontologia, revisar e testar propostas, e editar a ontologia com a ajuda do servidor de linguagem da COGL. O plano está em `openspec/changes/ontology-portal/`.

Este documento cresce junto com a implementação. As seções de uso (subir o Keycloak, a API e o front, e o que cada papel faz) entram na tarefa 8.1.

## Verificação do Cypher somente leitura

A consulta Cypher livre do portal depende de o Neo4j recusar escrita numa sessão de leitura, porque a edição community tem uma conta só, com acesso total (design, P4). O script abaixo confere isso contra o banco local:

```bash
.venv/bin/python -m portal.checks.neo4j_read_only
```

Resultado em 29/11/2026, com o driver `neo4j` 5.28.8 e o Neo4j 5.26.34 community:

| Tentativa numa sessão `READ` | Resultado |
|---|---|
| `CREATE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `MERGE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `SET` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `DELETE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `REMOVE` | recusada, `Neo.ClientError.Statement.AccessMode` |
| `CALL db.createLabel(...)` (procedimento que escreve) | recusada, `Neo.ClientError.Statement.AccessMode` |
| Consulta longa com `timeout` de 1 s | interrompida após 1,2 s, `Neo.ClientError.Transaction.TransactionTimedOutClientConfiguration` |

Antes e depois das tentativas, o grafo tinha os mesmos 132 nós e 236 arestas, sem nenhum nó ou propriedade de marcação.

Conclusão: o modo de leitura basta para impedir escrita, inclusive por procedimento. A lista de permissão de procedimentos continua no desenho como segunda barreira, porque há procedimentos de leitura que expõem mais do que o grafo (por exemplo, a configuração do servidor).

Dois cuidados de implementação apareceram na verificação:

- O `timeout` vai no decorador `neo4j.unit_of_work(timeout=...)` da função de transação. `neo4j.Query` com `timeout` só vale em `session.run`, e não em `execute_read`.
- O driver registra no log um aviso para cada rótulo ou propriedade desconhecida. O driver do portal abre com `notifications_min_severity="OFF"`, para que esses avisos não encham o log da API.
