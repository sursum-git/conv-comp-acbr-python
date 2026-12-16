# Pix Itaú B05 Accounts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir Pix Itaú B05 para conta de pagamento e poupança sem alterar conta corrente ou Pix por chave.

**Architecture:** A validação e a serialização permanecem concentradas em `_pix_banking_data_fields`. Ela selecionará o identificador A.113--114 e a conta A.24--43 conforme `BankAccount.account_type`, preservando o B05 existente.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240 SISPAG.

**Spec:** `docs/superpowers/specs/2026-12-16-itau-pix-b05-accounts-design.md`

## Global Constraints

- Aceitar somente B05 (`pix_key=None`) e câmara `009`.
- Mapear somente a API `account_type="02"` para o literal físico `PG`.
- Exigir 20 dígitos em `payment_account_number` para conta de pagamento.
- Manter ISPB e Pix por chave fora desta rota.
- Não produzir conteúdo parcial em nenhum erro.

## Review Focus

- Os 20 dígitos de conta de pagamento não podem ser truncados nem deslocados.
- Poupança deve conservar os DVs do caminho Pix DICT atual.
- Conta corrente não pode aceitar `payment_account_number` ignorado.
- A API não pode aceitar `"PG"` como um tipo de conta público.
- B05 deve manter suas reservas físicas e totalizações.

### Task 1: Serialização e validação B05

**Files:**
- Modify: `src/pagfor/itau.py`
- Modify: `tests/test_pagfor_itau.py`

**Interfaces:**
- Consumes: `PixTransferPayment`, `BankAccount.account_type` e `payment_account_number`.
- Produces: B05 com A.24--43 e A.113--114 corretos para `01`, `02` e `03`.

- [x] **Step 1: Escrever testes falhos de conta de pagamento e poupança**

Substituir as rejeições históricas de `02`/`03` por testes posicionais de
`PG` e `03`, incluindo a conta de pagamento completa em A.24--43. Cobrir
ausência/tamanho inválido de `payment_account_number`, o campo indevido em
01/03, `PG` público e atomicidade no segundo item.

- [x] **Step 2: Executar para confirmar a falha**

Run `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_itau.py -k "pix_banking_data and (payment or savings)"`.
Expected: FAIL porque o B05 aceita somente `account_type="01"`.

- [x] **Step 3: Implementar a seleção de conta B05**

Em `_pix_banking_data_fields`, escolher `01`, `PG` ou `03`; para `02`, usar
os 20 dígitos de `payment_account_number` como conta física. Rejeitar dados
que não serão serializados.

- [x] **Step 4: Executar testes focados e regressão Itaú**

Run `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_itau.py`.
Expected: PASS.

- [x] **Step 5: Commit**

Registrar `src/pagfor/itau.py` e `tests/test_pagfor_itau.py` com a mensagem
`feat(pagfor): amplia Pix B05 do Itaú`.

### Task 2: Documentação e verificação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-16-itau-pix-b05-accounts.md`

**Interfaces:**
- Consumes: suporte B05 da Task 1.
- Produces: documentação pública dos três tipos de conta e do limite de homologação.

- [x] **Step 1: Documentar o B05 expandido**

Descrever `01`/`02`/`03`, o mapeamento físico `PG`, os 20 dígitos e a
homologação pendente; não anunciar ISPB ou baixa automática.

- [x] **Step 2: Executar regressão relevante**

Run `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_itau.py`.
Expected: PASS.

- [x] **Step 3: Commit**

Registrar a documentação e os arquivos de plano com a mensagem
`docs(pagfor): documenta Pix B05 do Itaú`.
