# Pix Sicoob por dados bancários Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** gerar Pix Sicoob por dados bancários no B05 quando `pix_key=None`.

**Architecture:** manter a API pública e o A existente; bifurcar apenas o B
Pix para montar `G100=05` e o tipo de conta em G101. O caminho das chaves Pix
permanece no helper compartilhado atual.

**Tech Stack:** Python 3, pytest, CNAB 240 Sicoob v3.32.

**Spec:** `docs/superpowers/specs/2026-12-14-sicoob-pix-banking-data-design.md`

## Global Constraints

- `pix_key=None` seleciona B05; `pix_key=""` continua inválida.
- A e B repetem o mesmo tipo de conta `01`, `02` ou `03`.
- G101 informação 11 fica vazia e ISPB não é serializado.
- O Pix por chave `01`–`04` precisa continuar byte a byte compatível.
- A publicação exige testes focados, suíte completa, revisão independente e
  homologação bancária posterior do convênio.

## Review Focus

- Offsets de A/B e contagens/trailers do lote misto B05/chave.
- Não aceitar ISPB, mensagem ou dados bancários incompletos no B05.
- Não alterar largura nem semântica do B por chave.

### Task 1: Contrato executável RED

**Files:**
- Modify: `tests/test_pagfor_sicoob.py`

- [x] **Step 1: Cobrir B05 para conta corrente, de pagamento e poupança**

Validar A, B, TXID, espaços reservados, sequências e totais nas posições do
guia.

- [x] **Step 2: Cobrir lote misto e falhas atômicas**

Misturar B05 e chave; rejeitar ISPB, mensagem, conta/tipo inválidos, TXID fora
do limite e chave vazia sem devolver arquivo parcial.

- [x] **Step 3: Confirmar RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py -p no:cacheprovider`
Expected: FAIL porque `pix_key=None` ainda é rejeitado.

### Task 2: Gerador Sicoob

**Files:**
- Modify: `src/pagfor/sicoob.py`
- Modify: `tests/test_pagfor_sicoob.py`

- [x] **Step 1: Serializar B05 com helper de TXID compartilhado**

Usar `_transfer_txid_message_fields()` e preservar o caminho de chave.

- [x] **Step 2: Executar testes Sicoob**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Commit**

Commit: `feat(pagfor): adiciona Pix Sicoob por dados bancarios`.

### Task 3: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-sicoob-pix-banking-data.md`

- [x] **Step 1: Documentar seleção B05 e limites de homologação**

- [x] **Step 2: Executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Registrar evidências e commit**

Commit: `docs: documenta Pix Sicoob por dados bancarios`.

### Revisão e publicação

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com RED, GREEN e suíte completa.
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- Base: `86dc796`.
- Fonte primária: guia Sicoob CNAB 240 Pagamentos e Transferências v3.32,
  G031, G100 e G101.
- Baseline Sicoob: `129 passed`.
- RED: os testes B05 falharam porque `pix_key=None` era rejeitado pelo
  serializador de chaves; a montagem do teste foi corrigida antes do GREEN.
- GREEN Sicoob: `147 passed`.
- Suíte completa: `3952 passed in 93.25s`.
- Revisão independente: nenhum achado Critical ou Important; um Minor na
  descrição de P012 foi corrigido em `25c8b39` e a revisão posterior não
  encontrou achados.
- Integração: fast-forward em `master` até `4f5ef46`; validação no repositório
  principal: `3952 passed in 97.67s`.
- Publicação: `4f5ef46` enviado a `origin/master`.
