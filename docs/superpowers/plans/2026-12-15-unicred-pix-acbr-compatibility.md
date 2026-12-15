# Unicred Pix ACBr Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor Pix por chave da Unicred como perfil explícito de compatibilidade com o escritor ACBr.

**Architecture:** Estender `_TransferBatch042` com um callback Pix opcional e manter o conhecimento Unicred no serializador A/B. O gerador público seleciona o caminho somente com `pix_profile="acbr_compatibility"`.

**Tech Stack:** Python 3.12, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-15-unicred-pix-acbr-compatibility-design.md`

## Global Constraints

- O modo padrão, Unimed Lavras e O de compatibilidade permanecem byte a byte compatíveis.
- O perfil é `136/103/C/20/45/042`, P014 em branco, A+B e no máximo 49.999 pagamentos.
- Chaves Pix `01`–`05`; QR, DDA, retorno e baixa ficam fora do escopo.
- A implementação é compatibilidade de fonte ACBr, não homologação bancária.

## Review Focus

- Pix sem perfil continua recusado; perfil desconhecido gera diagnóstico claro.
- Um lote Pix misto, DDA, chave inválida ou segundo item inválido não gera conteúdo parcial.
- TXID, mensagem, chave, UG e ISPB ocupam exatamente as posições do B Delphi.
- `Beneficiary` e `IdentifiedParty` preservam as duas formas de A previstas pela fonte.
- O limite físico considera dois segmentos por Pix.

---

### Task 1: Perfil Pix e serialização A/B

**Files:**

- Modify: `src/pagfor/_cnab240_transfer_042.py`
- Modify: `src/pagfor/unicred_cooperativa.py`
- Modify: `tests/test_pagfor_unicred_cooperativa.py`

**Interfaces:**

- Consumes: `PixTransferPayment`, `_transfer_b_fields` e `_account_or_boleto_details`.
- Produces: `UnicredCooperativaPagForGenerator.generate(..., pix_profile="acbr_compatibility")`.

- [x] **Step 1: Write failing tests.** Cover `13600011C2045042 `, P014 blank, B position ranges, the five Pix types, source destination choices, errors, DDA, atomicity and the physical limit.
- [x] **Step 2: Run focused tests.** `python -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_cooperativa.py -k pix_acbr`; it failed because `pix_profile` was absent.
- [x] **Step 3: Implement callback and profile.** Add optional `pix_segments` to `_TransferBatch042`; serialize Unicred A/B with `pix_profile="acbr_compatibility"` while leaving other paths unchanged.
- [x] **Step 4: Run module tests.** Passed: 83 tests.
- [x] **Step 5: Commit.** `cb15597 feat(pagfor): adiciona Pix ACBr para Unicred`.

### Task 2: Exemplo e cobertura pública

**Files:**

- Modify: `examples/generate_pagfor_unicred_cooperativa.py`
- Modify: `tests/test_example_pagfor_unicred_cooperativa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**

- Consumes: perfil público criado na Task 1.
- Produces: CLI `--pix-acbr` e documentação com a fronteira de compatibilidade.

- [x] **Step 1: Write a failing CLI test.** Invoke `--pix-acbr`; assert lote `C/20/45/042`, P014 em branco e A+B.
- [x] **Step 2: Run the focused example test.** It failed because the option did not exist.
- [x] **Step 3: Add CLI and documentation.** Preserve existing modes and mark Pix Unicred as source compatibility without homologation.
- [x] **Step 4: Run full verification.** Passed: 4364 tests.
- [ ] **Step 5: Commit, fast-forward master and push.** Message: `docs(pagfor): documenta Pix ACBr Unicred`.

## Self-Review

- Task 1 covers every field fixed by the source, all input limits and preservation of existing modes.
- Task 2 exposes one explicit opt-in command and states the missing bank acceptance.
- The callback keeps the common 042 machinery reusable without changing existing banks.
