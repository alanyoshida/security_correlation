# Spec Delta

## Purpose

Acrescenta a proposta de edição manual, feita pelo editor do portal, às espécies de proposta.

## MODIFIED Requirements

### Requirement: Proposta como arquivo com evidência
Cada proposta SHALL ser um arquivo versionável com identificador estável, tipo (mapeamento, regra de relação, relação nova ou edição manual), o diff da ontologia e do adaptador, a taxa ou o suporte, amostras de acerto, contraexemplos e o impacto estimado. Uma proposta de edição manual MUST trazer, no lugar da taxa, das amostras e dos contraexemplos, o texto novo dos arquivos, a versão de partida, os avisos de lint e os defeitos do grafo que entram e saem com a edição.

#### Scenario: Conteúdo mínimo
- **WHEN** a descoberta gera uma proposta de mapeamento
- **THEN** o arquivo traz o identificador, o diff do adaptador, a taxa de casamento, a normalização, até 5 amostras de acerto, até 5 contraexemplos e o impacto estimado

#### Scenario: Identificador estável
- **WHEN** a descoberta roda de novo sobre os mesmos dados
- **THEN** a mesma proposta recebe o mesmo identificador e o arquivo não muda

#### Scenario: Proposta de edição manual
- **WHEN** uma pessoa salva uma edição da ontologia pelo editor do portal
- **THEN** o arquivo da proposta tem a espécie `edit`, o identificador `edt-` seguido do hash do conteúdo, o texto novo dos arquivos, a versão de partida e a evidência da edição, e passa na gramática das propostas
