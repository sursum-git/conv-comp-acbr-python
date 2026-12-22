# Itaú Payroll Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler retornos de folha Itaú C/30 nas formas 01 e 60 para conferência segura.

**Architecture:** Um parser C/30 dedicado reaproveita o leitor físico e a desserialização A/B/C/Z já estável do retorno Itaú C/20. D/E/F são preservados como complementos opacos e os dois formatos de trailer são identificados explicitamente, sem ampliar a API de fornecedor nem ativar baixa automática.

**Tech Stack:** Python 3.12, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-22-itau-payroll-return-design.md`

## Global Constraints

- Aceitar somente `341/(080|081)/C/30/(01|60)/040` e arquivo de retorno.
- Reconhecer somente os perfis `sispag_standard_18v2` e `acbr_salary_4x14` de trailer.
- Preservar D/E/F sem interpretar e manter `is_settled=False`, inclusive em produção.
- Não alterar a aceitação de `parse_itau_account_return()`, que continua exclusiva para C/20.
- Executar pytest com `-p no:cacheprovider`.
- Não alegar homologação nem baixa automática.

## Review Focus

- Trailer que pareça perfil ACBr, mas tenha acumuladores não zerados, precisa falhar em vez de ser lido como padrão SISPAG.
- O total deve somar somente A de inclusão, e divergência ou campo não numérico não pode devolver resultado parcial.
- B/C/D/E/F/Z devem permanecer no mesmo grupo lógico; C repetido é permitido, todos os demais complementos repetidos ou fora de ordem devem falhar.
- Formas 01 e 60 devem preservar A/B/C/Z identicamente, mas nunca herdar a baixa automática do caminho C/20.
- Empresa, conta e nome divergentes entre header de arquivo e de lote devem falhar, mesmo se o total coincidir.

---

### Task 1: Contrato e parser C/30

**Files:**
- Create: `tests/test_pagfor_itau_payroll_return.py`
- Create: `src/pagfor/itau_payroll_return.py`
- Modify: `src/pagfor/itau_account_return.py`
- Modify: `src/pagfor/__init__.py`

**Interfaces:**
- Consumes: `_read_itau_file(content, production, parse_batch, description)`, `_logical_groups(...)` and `_payment(...)` from `itau_account_return.py`.
- Produces: `parse_itau_payroll_return(content: bytes, *, production: bool = False) -> ItauPayrollReturn`.
- Produces: `ItauPayrollReturn(file_version: str, generated_on: date | None, batches: tuple[ItauPayrollReturnBatch, ...])`.
- Produces: `ItauReturnRawComplement(sequence: int, segment: str, raw_complement: str)` and the default-empty `ItauAccountReturnPayment.raw_complements` field.

- [x] **Step 1: Write the failing public-contract tests**

  Add hand-built CNAB fixtures and tests named
  `test_itau_payroll_return_reads_forms_and_trailer_profiles_for_manual_reconciliation`,
  `test_itau_payroll_return_preserves_d_e_f_and_reuses_b_c_z`, and
  `test_itau_payroll_return_keeps_supplier_parser_separate`. Assert both forms,
  both trailer-profile names, dates/values, B/C/Z data, opaque D/E/F data and
  `is_settled is False` with `production=True`.

- [x] **Step 2: Run the public-contract tests red**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_payroll_return.py -q`

  Expected: FAIL because `parse_itau_payroll_return` is not exported.

- [x] **Step 3: Implement the public parser and data model**

  Add `ItauReturnRawComplement` and a trailing default empty
  `raw_complements` field to `ItauAccountReturnPayment`. In the new module,
  use the shared A/B/C/Z parser after extracting D/E/F, build the dedicated
  return dataclasses, and force the reused payment to manual reconciliation.

- [x] **Step 4: Run the public-contract tests green**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_payroll_return.py -q`

  Expected: PASS.

- [x] **Step 5: Commit the parser contract**

  ```bash
  git add src/pagfor/itau_account_return.py src/pagfor/itau_payroll_return.py src/pagfor/__init__.py tests/test_pagfor_itau_payroll_return.py
  git commit -m "feat(pagfor): adiciona retorno de folha itau"
  ```

### Task 2: Controles e regressão

**Files:**
- Modify: `tests/test_pagfor_itau_payroll_return.py`
- Modify: `src/pagfor/itau_payroll_return.py`

**Interfaces:**
- Consumes: `parse_itau_payroll_return(...) -> ItauPayrollReturn` from Task 1.
- Produces: rejeição determinística de envelopes, identidades, grupos e trailers inválidos.

- [x] **Step 1: Write failing validation tests**

  Add `test_itau_payroll_return_rejects_bad_envelope_identity_groups_or_trailer`,
  including C/20, forma/versão inválidas, identidade de lote diferente,
  sequência lógica inválida, complemento duplicado/fora de ordem, contador,
  total, zeros/brancos do trailer e conteúdo `production` não booleano.

- [x] **Step 2: Run the validation test red**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_payroll_return.py -q`

  Expected: FAIL while an invalid control is still accepted.

- [x] **Step 3: Complete the structural validators**

  Validate C/30/01|60/040, identidade completa, ordem A/B/C*/D/E/F/Z,
  quantidade física, os dois trailers exatos e soma dos movimentos de
  inclusão. Raise `ValueError` before returning any batch when a control
  diverges.

- [x] **Step 4: Run focused and related regression tests**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_payroll_return.py tests/test_pagfor_itau_account_return.py tests/test_pagfor_itau.py -q`

  Expected: PASS.

- [x] **Step 5: Commit the validation coverage**

  ```bash
  git add src/pagfor/itau_payroll_return.py tests/test_pagfor_itau_payroll_return.py
  git commit -m "test(pagfor): valida retorno de folha itau"
  ```

### Task 3: Documentação, revisão e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-22-itau-payroll-return.md`

**Interfaces:**
- Consumes: API pública e limites entregues nas Tasks 1 e 2.
- Produces: documentação de uso, perfis aceitos, limitações e cobertura atualizados.

- [x] **Step 1: Document the parser and its limits**

  Registrar as duas formas, perfis de trailer, preservação D/E/F, ausência de
  baixa automática e necessidade de homologação por convênio.

- [x] **Step 2: Run the full suite**

  Run: `python -m pytest -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: Request whole-branch review, fix Critical/Important findings, and rerun the full suite**

- [ ] **Step 4: Mark the plan tasks complete, commit docs, merge into canonical `master`, push and verify remote synchronization**

