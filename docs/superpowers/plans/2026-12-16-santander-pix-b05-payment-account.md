# Pix B05 Santander para conta de pagamento Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Habilitar Pix Santander B05 para conta de pagamento com segmentos A/B/C corretos.

**Architecture:** O serializador Santander reconhecerá a conta de pagamento
para Pix por dados bancários, reutilizando o C local já validado para TED e
mantendo o serviço Pix `20`. A seleção de limite contará detalhes físicos para
permitir a mistura válida de Pix B05 comum e conta de pagamento sem exceder o
sequencial CNAB.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240 Santander.

**Spec:** `docs/superpowers/specs/2026-12-16-santander-pix-b05-payment-account-design.md`

## Global Constraints

- Manter Pix por chave, corrente e poupança byte a byte compatíveis.
- Usar somente `C/20/45/031`, câmara `009` e sequências físicas próprias.
- Exigir conta de pagamento numérica de 20 posições no segmento C.
- Não misturar a rota Pix com TED `C/23/03/031`.
- Não declarar homologação bancária.

## Review Focus

- `account_type="02"` deve usar C/20, e nunca o serviço 23 de TED.
- A deve zerar agência/conta e B deve gravar `02`, sem `PP`.
- C deve aparecer depois de B, com número de 20 dígitos e sequência física própria.
- Uma segunda transferência inválida não pode devolver bytes parciais.
- Um lote Pix misto não pode ultrapassar 99.999 detalhes físicos.

---

### Task 1: Serialização e validação do Pix em conta de pagamento

**Files:**
- Modify: `src/pagfor/santander.py`
- Modify: `tests/test_pagfor_santander.py`

**Interfaces:**
- Consumes: `PixTransferPayment` por dados bancários com `Beneficiary` e
  `BankAccount(account_type="02", payment_account_number=<20 dígitos>)`.
- Produces: `SantanderPagForGenerator.generate(...) -> GenerationResult` com
  `033/C/20/45/031` e A/B/C.

- [x] **Step 1: Escrever testes falhos da conta de pagamento Pix**

Cobrir bytes de lote, A/B/C, sequenciais, totais, Pix comum misturado, e
falhas atômicas para número ausente/inválido, ISPB e TXID.

- [x] **Step 2: Executar para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_santander.py -k pix_payment_account`

Expected: FAIL porque `account_type="02"` ainda é rejeitado no Pix B05.

- [x] **Step 3: Implementar a rota em `src/pagfor/santander.py`**

Separar a necessidade do segmento C da escolha do serviço TED, serializar A/B/C
para Pix conta de pagamento e aplicar limite de detalhes físicos no lote.

- [x] **Step 4: Executar testes focados e regressão Santander**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_santander.py`

Expected: PASS.

- [x] **Step 5: Commit**

Registrar código e testes com `feat(pagfor): habilita Pix Santander em conta de pagamento`.

### Task 2: Documentação pública

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-16-santander-pix-b05-payment-account.md`

**Interfaces:**
- Consumes: a rota Pix B05 com conta de pagamento da Task 1.
- Produces: instrução pública de uso, limites e dependência de homologação.

- [x] **Step 1: Documentar a rota Pix B05 de conta de pagamento**

Explicar `account_type="02"`, número de 20 dígitos, A/B/C, lote C/20/45/031,
mistura com Pix B05 comum e a necessidade de homologação.

- [x] **Step 2: Executar a regressão relevante**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_santander.py`

Expected: PASS.

- [ ] **Step 3: Commit**

Registrar documentação e plano com `docs(pagfor): documenta Pix Santander em conta de pagamento`.
