# Captura DDA Itaú — plano de implementação

**Objetivo:** disponibilizar leitura segura, para conferência, do retorno DDA
Itaú `341/084/I/03/022`.

**Arquitetura:** leitor próprio que usa infraestrutura CNAB e envelope físico
Itaú, sem herdar regras financeiras do SISPAG. O título é sempre o par físico
`G/H`; não há baixa ou deduplicação.

**Especificação:** `docs/superpowers/specs/2026-12-14-itau-dda-capture-design.md`

## Restrições

- Exigir `G/H`; rejeitar G sem H, H sem G, segmento extra ou ordem inválida.
- Não adicionar `is_settled`, `production`, baixa, envio ou agendamento.
- Preservar títulos repetidos, movimentos, campos brutos e linhas físicas.
- Ler `G.240` como código de juros.
- Manter intactos leitores SISPAG financeiros e os DDA Santander/Bradesco.

## Tarefas

### 1. Testes de contrato

- [x] Criar fixture válida para arquivo `341/084`, lote `I/03/022` e G/H.
- [x] Cobrir offsets, sentinelas, código de juros, totais, títulos repetidos e API pública.
- [x] Cobrir cabeçalhos, trailers, sequências, H obrigatório e campos reservados inválidos.
- [x] Executar o teste novo e registrar o RED da API ausente.

### 2. Leitor e modelos

- [x] Extrair somente helpers físicos comuns que tenham três consumidores DDA.
- [x] Criar dataclasses imutáveis para retorno, lote, título, partes e H.
- [x] Validar o envelope DDA Itaú, grupos e totais.
- [x] Exportar os tipos e parser em `pagfor`.
- [x] Executar os testes novos e registrar o GREEN.

### 3. Documentação e regressão

- [x] Documentar a API, manual legado e exigência de homologação.
- [x] Executar regressões Itaú e suíte completa.

### 4. Revisão e publicação

- [x] Solicitar revisão independente.
- [x] Corrigir achados Critical/Important com teste RED e GREEN (nenhum achado).
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- RED: `17 failed` por ausência de `parse_itau_dda_return`.
- GREEN DDA: `54 passed` nos leitores DDA Itaú, Santander e Bradesco.
- Regressão Itaú: `372 passed` em `tests/test_pagfor_itau*.py`.
- Suíte completa: `3865 passed` com `pytest -q -p no:cacheprovider`.
- Revisão independente: nenhum achado Critical ou Important.
- Integração: fast-forward em `master` de `e8ba7f4` para `96d9bc4`.
- Validação em `master`: `3865 passed` com `pytest -q -p no:cacheprovider`.
- Publicação: `e8ba7f4` → `0a954e8` em `origin/master`.
