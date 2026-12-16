# Retorno em conta Unicred Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler retornos CNAB-240 Unicred de pagamentos em conta para conferência, com a leitura específica A/B/C do ACBr.

**Architecture:** Um módulo dedicado valida o envelope `136/103/C/20/*/042` e compartilha somente a infraestrutura física CNAB-240 e os modelos de B convencional/C. Seus modelos próprios evitam atribuir semântica genérica a Pix ou Z que o leitor Delphi não fornece.

**Tech Stack:** Python 3.13, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-unicred-account-return-design.md`

## Global Constraints

- Aceitar exclusivamente as formas `01`, `03` e `41` no envelope `136/103/C/20/042`.
- Seguir offsets do `TArquivoR_UnicredCooperativa` do ACBr.
- Preservar D/E/F/Z sem interpretar ocorrência ou autenticação.
- Nunca marcar um pagamento como liquidado.
- Não alegar homologação ou baixa produtiva.

## Review Focus

- B Pix usa 128–226 como mensagem inteira; o teste `test_reads_pix_b_without_inventing_occurrences` impede confundir UG/ISPB com ocorrências.
- A usa nome de 20 posições, embora a remessa possa escrever 30; `test_reads_only_the_twenty_characters_used_by_acbr_for_a_name` protege esse limite.
- Complementos D/E/F/Z repetidos e fora da ordem canônica devem permanecer brutos; `test_keeps_raw_unicred_complements_in_physical_order` protege a associação física.
- Cabeçalho/lote incompatível deve ser rejeitado; `test_rejects_unicred_envelopes_outside_the_supported_profile` protege o perfil estrito.
- Ctrl-Z e a contagem física de complementos devem permanecer aceitos/validados; `test_validates_unicred_return_counts_and_terminal_ctrl_z` protege o envelope.

---

### Task 1: Leitor dedicado de retorno Unicred

**Files:**
- Create: `src/pagfor/unicred_account_return.py`
- Create: `tests/test_pagfor_unicred_account_return.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_read_rows`, `_read_lots`, `_read_date`, `_read_amount` e `_occurrences` de `src/pagfor/_cnab240_return.py`; `AcbrAccountReturnBeneficiary` e `AcbrAccountReturnRetention` de `src/pagfor/_acbr_account_return.py`.
- Produces: `UnicredAccountReturn`, `UnicredAccountReturnBatch`, `UnicredAccountReturnPayment`, `UnicredAccountReturnPixBeneficiary`, `UnicredAccountReturnRawComplement` e `parse_unicred_account_return(content: bytes)`.

- [ ] **Step 1: Write the failing tests**

Create hand-built 240-byte fixtures for A, B convencional, B Pix, C, D/E/F/Z,
batch and file records. Assert valid forms, A offsets including `ted_purpose`,
B/C values, raw physical complements, `is_settled=False`, Ctrl-Z/counts and
rejection of profile/sequence/count errors.

- [ ] **Step 2: Run the focused tests to verify RED**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_account_return.py`

Expected: FAIL because the public parser does not yet exist.

- [ ] **Step 3: Implement the dedicated parser and public export**

Add the dedicated dataclasses and parser. Reuse common CNAB parsing helpers,
but keep Pix and non-B/C complements separate from the generic account-return
reader. Export only the intended public types/functions.

- [ ] **Step 4: Run the focused tests to verify GREEN**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_account_return.py`

Expected: PASS.

- [ ] **Step 5: Document the scope**

Replace the Unicred return pending note in `README.md` and
`docs/pagfor-cobertura.md` with the strict compatibility profile and explicit
conference/no-settlement limitations.

- [ ] **Step 6: Run the complete suite and commit**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS. Commit the parser, tests and documentation with
`feat(pagfor): lê retorno de conta Unicred`.
