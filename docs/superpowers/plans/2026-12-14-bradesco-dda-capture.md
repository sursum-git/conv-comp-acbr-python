# Captura DDA Bradesco — plano de implementação

**Objetivo:** disponibilizar leitura segura, para conferência, do retorno
Multipag Bradesco `089/I/03/022`.

**Arquitetura:** leitor próprio, reutilizando somente envelope Multipag e
infraestrutura CNAB 240. O parser modela `G`, `H` e `Y-03`, preserva a origem
física e não compartilha semântica de baixa com o retorno financeiro de
boletos.

**Especificação:** `docs/superpowers/specs/2026-12-14-bradesco-dda-capture-design.md`

## Restrições

- Aceitar `G`, `G/H`, `G/Y-03` e `G/H/Y-03`, sempre com `G` primeiro.
- Não criar `is_settled`, `production`, baixa, envio ou agendamento.
- Preservar títulos repetidos, movimentos e linhas físicas.
- Manter `parse_bradesco_boleto_return` e o seu `J53` inalterados.
- Não aceitar `Y-51` no retorno sem homologação específica.

## Tarefas

### 1. Testes de contrato

- [x] Criar fixture de arquivo/lote `237/089/I/03/022` com `G`, `H` e `Y-03`.
- [x] Cobrir extração posicional, opcionais, moeda, totais, repetição e API pública.
- [x] Cobrir banco/versão/cabeçalho/trailer/ordem/Y-03 inválidos.
- [x] Executar o teste novo e registrar o RED da API ausente.

### 2. Leitor e modelos

- [x] Reaproveitar a leitura do envelope Multipag sem alterar contratos públicos existentes.
- [x] Criar dataclasses imutáveis para retorno, lote, título, partes, `H` e `Y-03`.
- [x] Validar grupos, campos reservados, contagens e totalização aplicável.
- [x] Exportar todos os tipos e o parser em `pagfor`.
- [x] Executar o teste novo e registrar o GREEN.

### 3. Documentação e regressão

- [x] Documentar API, limites e necessidade de homologação no README e matriz.
- [x] Executar testes Bradesco focados e a suíte completa.

### 4. Revisão e publicação

- [x] Solicitar revisão independente.
- [x] Corrigir achados Critical/Important com teste RED e GREEN (nenhum achado).
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- RED: `20 failed` por ausência de `parse_bradesco_dda_return`.
- GREEN focado: `20 passed` em `tests/test_pagfor_bradesco_dda_return.py`.
- Regressão Bradesco: `515 passed` nos testes `test_pagfor_bradesco*.py`.
- Suíte completa: `3848 passed` com `pytest -q -p no:cacheprovider`.
- Revisão independente: nenhum achado Critical ou Important.

## Integração

- Integrado por fast-forward no `master`: `0975f0f` → `4d9b2cd`.
- Validação no `master`: `3848 passed` com `pytest -q -p no:cacheprovider`.
- Push concluído para `origin/master`: `0975f0f` → `d7624a2`.
