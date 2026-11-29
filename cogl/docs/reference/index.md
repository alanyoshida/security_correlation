# Referência

Uma página por tipo de arquivo, com uma entrada para cada palavra da gramática:

- [Ontologia](ontology.md) (`ontology.yaml`)
- [Adaptador de fonte](adapter.md) (`adapters/<fonte>.yaml`)
- [Padrão de investigação](pattern.md) (`patterns/<técnica>.yaml`)

Cada entrada diz onde a palavra aparece (o caminho na gramática), a descrição, o tipo de valor, os valores aceitos, se é obrigatória, de onde vem (LinkML ou própria da COGL), um exemplo e, quando há, a diferença em relação ao LinkML. O endereço de uma entrada é `reference/<tipo>/#<palavra>`, por exemplo [`reference/ontology/#single_source`](ontology.md#single_source); é para lá que leva o link da documentação ao passar o mouse no editor.

As páginas são geradas das gramáticas e de `cogl/src/cogl/grammar/keywords.yaml` por

```console
$ .venv/bin/python -m cogl.refdocs
```

Não edite as páginas à mão: mude a `description` na gramática, ou a origem, o exemplo e a nota em `keywords.yaml`, e gere de novo. `.venv/bin/python -m cogl.refdocs --check` não escreve nada e falha se alguma página estiver desatualizada; os testes do pacote fazem a mesma conferência.

A gramática das propostas da descoberta pertence ao projeto (`discovery/grammar/proposal.schema.yaml`, registrada com `language.register_grammar`) e não tem página aqui; cada palavra dela tem `description` na própria gramática.
