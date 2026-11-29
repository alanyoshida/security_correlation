# Quick start

Do zero até a primeira ontologia validada. Precisa de Python 3.11 ou mais novo e de uma cópia do repositório; todos os comandos rodam na raiz dele, num terminal Linux ou macOS.

## 1. Criar o ambiente

O ambiente virtual fica em `.venv/`, na raiz, fora do git. A instalação traz o pacote `cogl` em modo editável, com o servidor de linguagem e as ferramentas deste site.

<!-- run: install -->
```console
$ python3 -m venv .venv
$ .venv/bin/pip install -r requirements.txt
```

Confira se o comando `cogl` responde:

<!-- run -->
```console
$ .venv/bin/cogl --help | head -1
usage: cogl [-h] {validate,verify,compare} ...
```

## 2. Escrever uma ontologia mínima

Uma ontologia mora numa pasta, no arquivo `ontology.yaml`. Crie a pasta:

<!-- run -->
```console
$ mkdir -p minha-ontologia
```

e salve nela, como `minha-ontologia/ontology.yaml`, dois tipos e uma relação entre eles:

<!-- check: ontology file=minha-ontologia/ontology.yaml -->
```yaml
language: "1.0"
version: 0.1.0
description: Minha primeira ontologia.

types:
  Server:
    storage: graph
    key: hostname
    description: A machine that runs services.
    attributes:
      hostname: {required: true}
  Team:
    storage: graph
    key: team_id
    description: A team that answers for servers.
    attributes:
      name: {required: true}

relationships:
  - name: OWNED_BY
    from: [Server]
    to: [Team]
    description: Which team answers for the server.
```

O que cada parte quer dizer:

- `language` é a versão da COGL em que o arquivo foi escrito, e `version`, a versão do conteúdo.
- `Server` e `Team` são **tipos raiz** (não têm `is_a`), então cada um diz onde seus nós moram (`storage: graph`, o banco de grafo) e qual é o seu ID canônico (`key`).
- `OWNED_BY` é uma **relação**: liga um `Server` (em `from`) a um `Team` (em `to`). O nome, em maiúsculas, é o tipo da aresta no Neo4j.

## 3. Validar

<!-- run -->
```console
$ .venv/bin/cogl validate minha-ontologia
ok: 2 types, 1 relationships, 0 pattern(s), 0 adapter(s)
```

Agora quebre o arquivo de propósito, trocando o destino da relação por um tipo que não existe, e valide outra vez:

<!-- run -->
```console
$ sed -i.bak 's/to: \[Team\]/to: [Group]/' minha-ontologia/ontology.yaml
$ .venv/bin/cogl validate minha-ontologia
error: ontology.yaml: relationship OWNED_BY: to: unknown type 'Group'
```

O erro diz o arquivo, o elemento (`relationship OWNED_BY`), a palavra (`to`) e o motivo, e o comando sai com código diferente de zero. Desfaça a troca e confira que voltou a passar:

<!-- run -->
```console
$ mv minha-ontologia/ontology.yaml.bak minha-ontologia/ontology.yaml
$ .venv/bin/cogl validate minha-ontologia
ok: 2 types, 1 relationships, 0 pattern(s), 0 adapter(s)
```

## Próximos passos

- Entenda as peças em [Conceitos](concepts.md).
- Acrescente herança, listas de valores e regras seguindo [Estender a ontologia](guides/extend-ontology.md).
- Configure o [editor](editor.md) para ter autocomplete e os erros enquanto escreve.
- Valide a ontologia do projeto: `.venv/bin/cogl validate ontology`.
