## ADDED Requirements

### Requirement: Erros do arquivo de potes de ouro enquanto se digita
No editor do portal, o `crown_jewels.yaml` SHALL receber do servidor de linguagem os erros de forma e o autocomplete das chaves da gramática dos potes de ouro, como os arquivos da COGL. O caminho da gramática no servidor MUST NOT chegar ao navegador.

#### Scenario: Declaração sugerida incompleta
- **WHEN** a pessoa abre no Editor a declaração esboçada de uma sugestão e apaga a chave `reason`
- **THEN** o editor marca o erro de forma na declaração antes de salvar
