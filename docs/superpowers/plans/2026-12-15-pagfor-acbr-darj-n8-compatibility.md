# PagFor DARJ N8 ACBr Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar DARJ/N8 em perfis opt-in compatíveis com os writers ACBr para Santander, Bradesco e Sicoob.

**Architecture:** Um helper compartilhado transforma um lote exclusivo de `DarjPayment` em detalhes N/N8. Cada banco possui um builder curto que preserva seu header, trailer e envelope de lote próprios. O perfil é explícito e não toca as rotas manuais existentes.

**Tech Stack:** Python 3.12+, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-pagfor-acbr-darj-n8-compatibility-design.md`

## Global Constraints

- Aceitar somente `darj_profile="acbr_compatibility"`; qualquer outro valor é diagnóstico em `darj_profile`.
- O perfil é de compatibilidade de fonte ACBr e não declara homologação bancária.
- Cada arquivo contém apenas `DarjPayment`, com no máximo 99.999 guias e falha atômica.
- Manter as rotas normais, manuais e de manutenção sem mudança de comportamento.
- Santander `060/C/22/21/030` e Bradesco `089/C/22/21/040` usam débito em branco; Sicoob `087/C/22/21/012` usa débito `01`.
- Bradesco e Sicoob rejeitam DDA no perfil; nenhum perfil novo inclui retorno ou manutenção.

## Review Focus

- Bradesco deve manter o indicador de débito em branco no perfil N8, em vez do `01` manual de N1--N4.
- Sicoob deve manter as 199 posições reservadas em branco no trailer tributário.
- Referências vazias devem ocupar 40 espaços sem transformar erro em conteúdo parcial.
- Uma segunda guia inválida deve manter a remessa sem `content` e apontar sua `payer_reference`.
- O perfil não pode aceitar `dda=True` silenciosamente nem alterar a geração normal sem perfil.

---

### Task 1: Núcleo compartilhado DARJ/N8

**Files:**

- Modify: `src/pagfor/_cnab240_darj.py`
- Create: `tests/test_pagfor_acbr_darj.py`

**Interfaces:**

- Consumes: `DarjPayment`, `_darj_segment`, `_InvalidField`, `_identifier`, `_zero_padded_reference`.
- Produces: `_resolve_acbr_darj_compatibility(darj_profile) -> Diagnostic | bool`, `_require_acbr_darj_payments(...)`, `_acbr_darj_batch_details(payments, bank, *, mixed_message) -> tuple[list[str], str, int]`.

- [ ] **Step 1: Write failing unit tests for the shared profile**

Add tests that call the new helper with a CPF DARJ of receita `59`, período `3`, valores de principal/atualização/mora/multa e referência/Nosso Número em branco. Assert literal N8 fields `0059  `, CPF tipo `02`, inscrição/origem/período preenchidos e 40 espaços de referências. Add a mixed-payment test that requires an `_InvalidField` with the second guide reference.

- [ ] **Step 2: Run the focused test to verify it fails**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py -v`

Expected: FAIL because the shared compatibility helpers do not exist.

- [ ] **Step 3: Implement shared `DarjPayment` compatibility helpers**

Add the profile resolver, exclusivity/limit guard, source-compatible identifier normalization and batch detail builder in `_cnab240_darj.py`. Reuse `_darj_segment`; do not duplicate its amount/date serialization.

- [ ] **Step 4: Run the focused test to verify it passes**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_cnab240_darj.py tests/test_pagfor_acbr_darj.py
git commit -m "feat(pagfor): adiciona núcleo DARJ ACBr"
```

### Task 2: Perfis Santander, Bradesco e Sicoob

**Files:**

- Modify: `src/pagfor/santander.py`
- Modify: `src/pagfor/bradesco.py`
- Modify: `src/pagfor/sicoob.py`
- Modify: `tests/test_pagfor_acbr_darj.py`

**Interfaces:**

- Consumes: `_acbr_darj_batch_details`, `_require_acbr_darj_payments` e `_resolve_acbr_darj_compatibility` de Task 1.
- Produces: `generate(..., darj_profile: str | None = None)` nos três geradores.

- [ ] **Step 1: Write failing public generator tests**

Parametrize os três geradores e bancos. Assert headers, `C/22/21/<versão>`, débito esperado, sequência N, total e trailer. Add tests for ausência/perfil inválido, duas guias, CNPJ/CPF, segunda guia inválida, lote misto, 100.000 guias e `dda=True` no Bradesco/Sicoob.

- [ ] **Step 2: Run the focused test to verify it fails**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py -v`

Expected: FAIL because the three public generator signatures/builders do not support `darj_profile`.

- [ ] **Step 3: Implement bank-specific dedicated builders**

Create dedicated builders using each bank's existing `_company_fields`, header fields and `_finish_transfer_file`. Route only when the profile resolver enables it. Preserve Santander file reserve; emit Bradesco layout `040` with blank debit fields; emit Sicoob layout `012`, debit `01` and 199 blank reserved positions.

- [ ] **Step 4: Run generator and bank regression tests**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py tests/test_pagfor_santander.py tests/test_pagfor_bradesco.py tests/test_pagfor_sicoob.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/santander.py src/pagfor/bradesco.py src/pagfor/sicoob.py tests/test_pagfor_acbr_darj.py
git commit -m "feat(pagfor): adiciona DARJ ACBr a Santander Bradesco e Sicoob"
```

### Task 3: Exemplos, cobertura e documentação pública

**Files:**

- Modify: `examples/generate_pagfor_santander.py`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `examples/generate_pagfor_sicoob.py`
- Modify: `tests/test_pagfor_acbr_darj.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**

- Consumes: os três `generate(..., darj_profile="acbr_compatibility")` da Task 2.
- Produces: flag de exemplo `--darj-acbr` e documentação de uso/limitações.

- [ ] **Step 1: Write failing executable-example tests**

Execute cada script com `--darj-acbr` e um caminho temporário. Assert arquivo ASCII de 240 posições, banco, forma `21` e versão esperada.

- [ ] **Step 2: Run the example tests to verify they fail**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py -v`

Expected: FAIL because the flags/examples do not exist.

- [ ] **Step 3: Implement the example flags and documentation**

Create uma guia DARJ fictícia por script, passe o perfil explicitamente e descreva no README/matriz os três envelopes, a limitação de homologação e a ausência de retorno/manutenção.

- [ ] **Step 4: Run the focused examples and documentation regression tests**

Run: `py -3.13 -m pytest tests/test_pagfor_acbr_darj.py tests/test_example_pagfor_santander.py tests/test_example_pagfor_bradesco.py tests/test_example_pagfor_sicoob.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add examples/generate_pagfor_santander.py examples/generate_pagfor_bradesco.py examples/generate_pagfor_sicoob.py tests/test_pagfor_acbr_darj.py README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta DARJ ACBr por banco"
```

## Final verification

- [ ] Run `py -3.13 -m pytest` and retain its full exit status.
- [ ] Request a fresh whole-branch review focused on envelope differences, error attribution and backwards compatibility.
- [ ] If review has Critical or Important findings, reproduce each with a failing test, fix in one pass and rerun the full suite.
- [ ] Merge the reviewed branch into `master`, rerun the full suite on the merge result and push `master` because this workflow was explicitly authorized by the user.
