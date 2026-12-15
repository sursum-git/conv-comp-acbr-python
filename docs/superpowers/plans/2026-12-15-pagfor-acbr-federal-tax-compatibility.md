# Tributos Federais ACBr PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar GPS, DARF e DARF Simples de compatibilidade ACBr para CECRED, Cresol, Safra, Unicred Cooperativa e HSBC.

**Architecture:** Um núcleo de validação e serialização N1/N2/N3 permanecerá compartilhado. Cada adaptador seleciona apenas seu envelope CNAB e expõe o opt-in `tax_profile="acbr_compatibility"`; o perfil não aceita opções que alterem serviço ou forma.

**Tech Stack:** Python 3, dataclasses imutáveis, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-pagfor-acbr-federal-tax-compatibility-design.md`

## Global Constraints

- Não alterar o comportamento público existente quando `tax_profile` estiver ausente.
- Não afirmar homologação bancária; documentar compatibilidade com a fonte ACBr.
- Usar `tax_profile="acbr_compatibility"` como único opt-in de tributos.
- Cobrir cada nova rota por testes RED→GREEN e executar a suíte completa antes da integração.

## Review Focus

- Guia tributária em lote misto deve falhar antes de gerar conteúdo parcial.
- Item tributário inválido depois de um item válido deve informar a referência correta.
- DARF Simples com vencimento preenchido deve ser rejeitado em todos os adaptadores.
- DDA, Pix e concessão não podem ser combinados com o perfil tributário.
- A contagem física deve permitir 99.999 N, mas rejeitar 100.000 antes da serialização.

---

### Task 1: Núcleo de perfil tributário compartilhado

**Files:**
- Modify: `src/pagfor/_cnab240_federal_tax.py`
- Modify: `src/pagfor/_cnab240_supplier.py`
- Test: `tests/test_pagfor_acbr_federal_taxes.py`

**Interfaces:**
- Produces: `_resolve_acbr_federal_tax_compatibility(tax_profile: str | None) -> Diagnostic | bool`.
- Produces: `_acbr_federal_tax_batch_details(payments, bank: str, mixed_message: str) -> tuple[list[str], str, int]`.
- Produces: `_SupplierBatch` support for a tax-only build path.

- [x] **Step 1: Write failing tests for Cresol and Safra GPS profile output**
- [x] **Step 2: Run the selected tests and verify rejection because `tax_profile` is unsupported**
- [x] **Step 3: Implement the shared profile, validation and supplier hook**
- [x] **Step 4: Run selected tests and verify they pass**

### Task 2: Adaptadores com builders próprios

**Files:**
- Modify: `src/pagfor/cecred.py`
- Modify: `src/pagfor/unicred_cooperativa.py`
- Modify: `src/pagfor/hsbc.py`
- Test: `tests/test_pagfor_acbr_federal_taxes.py`

**Interfaces:**
- Consumes: shared tax profile and batch-details helper from Task 1.
- Produces: public `tax_profile` support in the three listed generators.

- [ ] **Step 1: Write failing tests for CECRED, Unicred and HSBC GPS/DARF/DARF Simples envelopes**
- [ ] **Step 2: Run the selected tests and verify expected unsupported-profile failures**
- [ ] **Step 3: Implement bank-specific envelope routing without duplicating N serialization**
- [ ] **Step 4: Run the selected tests and verify they pass**

### Task 3: Regressions, examples and coverage documentation

**Files:**
- Modify: `tests/test_pagfor_acbr_federal_taxes.py`
- Modify: `examples/generate_pagfor_cecred.py`
- Modify: `examples/generate_pagfor_cresol.py`
- Modify: `examples/generate_pagfor_safra.py`
- Modify: `examples/generate_pagfor_unicred_cooperativa.py`
- Modify: `examples/generate_pagfor_hsbc.py`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: public `tax_profile="acbr_compatibility"` on five generators.
- Produces: documented CLI examples and regression coverage for errors and limits.

- [ ] **Step 1: Write failing tests for profile mutual exclusion, late invalid data, N3 and limit behavior**
- [ ] **Step 2: Run the tests and verify expected failures**
- [ ] **Step 3: Complete validation, examples and coverage matrix**
- [ ] **Step 4: Run focused tests and the complete suite**

### Task 4: Review and integration

**Files:**
- Review: branch diff and full test suite

- [ ] **Step 1: Run full suite from the feature branch**
- [ ] **Step 2: Request independent whole-branch review and fix critical or important findings with RED→GREEN tests**
- [ ] **Step 3: Commit, merge into `master`, push and verify remote synchronization**
