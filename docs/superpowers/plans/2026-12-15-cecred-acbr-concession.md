# CECRED ACBr concession remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar o O simples de compatibilidade ACBr ao gerador CECRED sem mudar sua remessa padrão.

**Architecture:** Extrair a interpretação das opções do perfil ACBr do helper de fornecedores e reutilizá-la no construtor CECRED específico. O CECRED continuará montando seus cabeçalhos exclusivos, enquanto o O e os trailers usam helpers compartilhados.

**Tech Stack:** Python 3.12, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-15-cecred-acbr-concession-design.md`

## Global Constraints

- O modo padrão CECRED deve permanecer byte a byte compatível.
- O perfil é opt-in e não deve alegar homologação ou aceite bancário.
- O arquivo é `085/088`; lote `C/<serviço>/<forma>/045`; P014 em branco.
- Aceitar apenas `ConcessionPayment`, no máximo 99.999 itens, sem DDA/W/5/Z.

## Review Focus

- Serviço ou forma omitidos devem diagnosticar o campo correto.
- `ConcessionPayment` sem perfil deve continuar rejeitado no modo padrão.
- Um item A/B ou J misturado a O deve falhar sem gerar conteúdo parcial.
- O segundo O inválido deve preservar sua referência no diagnóstico.
- Formas não usuais do enum ACBr devem conservar `045` e P014 em branco.

---

### Task 1: Contrato de compatibilidade O

**Files:**

- Modify: `tests/test_pagfor_cecred.py`
- Modify: `src/pagfor/_cnab240_supplier.py`
- Modify: `src/pagfor/cecred.py`

**Interfaces:**

- Consumes: `ConcessionPayment`, `_concession_segment`, `PaymentRemittance`.
- Produces: `CecredPagForGenerator.generate(..., concession_profile, concession_service, concession_form, concession_debit_indicator)`.

- [x] **Step 1: Write the failing tests.** Assert `08500011C2211045 ` for a valid O, plus missing option, mixing, DDA, invalid second O and 99.999-limit cases.
- [x] **Step 2: Run the focused test.** `python -m pytest -q -p no:cacheprovider tests/test_pagfor_cecred.py -k acbr_compatibility`; it failed because `generate` did not accept `concession_profile`.
- [x] **Step 3: Extract profile-option validation and implement the CECRED O builder.** Create an internal resolver in `_cnab240_supplier.py`; make Cresol/Safra consume it. In `cecred.py`, use the resolver and the CECRED header/lote with `_concession_segment` and `_finish_transfer_file` for O-only batches.
- [x] **Step 4: Run `python -m pytest -q -p no:cacheprovider tests/test_pagfor_cecred.py`.** Passed as part of the 87-test CECRED coverage run.
- [x] **Step 5: Commit the implementation.** `b441f50 feat(pagfor): adiciona O ACBr para CECRED`.

### Task 2: Exemplo e cobertura pública

**Files:**

- Modify: `examples/generate_pagfor_cecred.py`
- Modify: `tests/test_example_pagfor_cecred.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**

- Consumes: perfil público da Task 1.
- Produces: CLI `--concessionaria`, `--servico` e `--forma`.

- [x] **Step 1: Write the failing example test.** Invoke `--concessionaria`; assert `08500011C2211045 ` in seu lote.
- [x] **Step 2: Run `python -m pytest -q -p no:cacheprovider tests/test_example_pagfor_cecred.py -k concessionaria`.** It failed because the option did not exist.
- [x] **Step 3: Add CLI and document the compatibility boundary.** Mark the matrix as source compatibility implemented, with bank acceptance pending.
- [x] **Step 4: Run `python -m pytest -q -p no:cacheprovider`.** 4.337 tests passed.
- [x] **Step 5: Commit, fast-forward master and push.** `docs(pagfor): documenta O ACBr CECRED`.

## Self-Review

- Task 1 covers bytes, limits, diagnostics and isolamento do perfil.
- Task 2 proves usage public and declares the lack of homologation.
- Existing CECRED regression tests keep the default output protected.
