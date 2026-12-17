# Segmento C de retenções BB Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar e ler retenções do Segmento C para pagamentos em conta do Banco do Brasil sem regredir os contratos CNAB existentes.

**Architecture:** Um wrapper específico do BB representa o pagamento em conta com retenções. O gerador reutiliza a serialização genérica C, com a variante BB que deixa a conta de pagamento em branco; o leitor reutiliza a estrutura de retenção de retorno ACBr e preserva o C legado. A validação de sequência aceita tanto a emissão física Python como o sequencial duplicado do ACBr.

**Tech Stack:** Python 3, dataclasses, pytest, serialização CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-17-bb-segment-c-retentions-design.md`

## Global Constraints

- O trabalho ocorre no worktree isolado e na branch `codex/bb-segment-c-retentions`.
- Produção só é escrita depois de um teste correspondente falhar.
- O C BB deixa as posições 128–240 em branco; Bradesco conserva o formato atual.
- C estruturado de retorno BB nunca confirma baixa automática nesta entrega.
- Não alterar arquivos não relacionados nem `AGENTS.md` do checkout principal.
- Fazer commit seletivo e publicar no `master` somente após revisão e verificação.

## Review Focus

- `BBRetentionPayment` com `payment_account` preenchido deve falhar antes de serializar qualquer arquivo; cobrir em Task 1.
- A/B/C com mais de uma retenção deve usar sequenciais físicos sem pular o próximo A e trailer físico correto; cobrir em Task 1.
- O C Bradesco deve manter bytes de conta de pagamento após a parametrização; cobrir em Task 1 pelo teste existente de Bradesco.
- Um C ACBr com sequencial repetido deve ser lido sem deslocar o sequencial do A seguinte; cobrir em Task 2.
- Um C BB estruturado sem ocorrência negativa ainda deve permanecer manual; cobrir em Task 2.

---

### Task 1: API e remessa BB com Segmento C

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `src/pagfor/_cnab240_segment_c.py`
- Modify: `src/pagfor/banco_do_brasil.py`
- Test: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Produces: `BBRetentionPayment(payment: AccountPayment, retentions: tuple[Cnab240Retention, ...])`.
- Produces: a BB account remittance whose C records have 240 bytes and blank positions 128–240.
- Consumes: `_segment_c(..., allow_payment_account=False)` for BB while the default remains compatible with Bradesco.

- [ ] **Step 1: Write the failing remittance tests**

Add tests that import `BBRetentionPayment`, create A/C and A/B/C payments, and assert literal C positions, physical sequences, trailer count and A-only financial total. Add invalid wrapper, nonempty `payment_account`, cancellation/mixed-lot, and detail-limit cases.

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_banco_do_brasil.py -k "retention"`

Expected: FAIL because `BBRetentionPayment` and BB C generation do not exist.

- [ ] **Step 3: Implement the smallest compatible BB wrapper and writer path**

Add the public dataclass and union/export entries. Parameterize `_segment_c` only for the BB blank-account variant. Unwrap and validate `BBRetentionPayment` before batch classification, preflight its physical count, append C after A/B, and retain A-only financial total.

- [ ] **Step 4: Run remittance and Bradesco regression tests**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_banco_do_brasil.py tests/test_pagfor_bradesco.py`

Expected: PASS.

- [ ] **Step 5: Commit Task 1**

```bash
git add src/pagfor/models.py src/pagfor/__init__.py src/pagfor/_cnab240_segment_c.py src/pagfor/banco_do_brasil.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat(pagfor): gera retenções no Banco do Brasil"
```

### Task 2: Retorno BB estruturado e documentação

**Files:**
- Modify: `src/pagfor/bb_account_return.py`
- Modify: `tests/test_pagfor_bb_account_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: C BB emitido pela Task 1 and `AcbrAccountReturnRetention`.
- Produces: `BBAccountReturnPayment.retentions: tuple[AcbrAccountReturnRetention, ...]`.
- Preserves: `credited_payment_account` for the legacy account-only C.

- [ ] **Step 1: Write the failing return tests**

Create raw C fixtures with hand-written IR, ISS, IOF, dedução, acréscimo, conta substituta and INSS values. Assert structured values, manual settlement, repeated-C order, Python physical C, ACBr duplicated C and blank C compatibility. Assert an invalid C occurrence blocks settlement.

- [ ] **Step 2: Run the new return tests to verify they fail**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_bb_account_return.py`

Expected: FAIL because C values are discarded and repeated C is rejected.

- [ ] **Step 3: Implement structured C parsing and sequence compatibility**

Append `retentions` at the end of `BBAccountReturnPayment`. Parse only a C whose 18–127 range is structured as a retention; retain the legacy credited account behavior otherwise. Allow C after C. Track expected and previous physical sequence so C can be normal, ACBr-duplicated, or blank without corrupting A sequence validation.

- [ ] **Step 4: Document the public input and manual-settlement rule**

Add a BB retention example to README and update the coverage matrix with the writer/reader boundary and the need for bank homologation.

- [ ] **Step 5: Run focused verification and mutation checks**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_banco_do_brasil.py tests/test_pagfor_bb_account_return.py tests/test_pagfor_bradesco.py`

Expected: PASS. Temporarily remove the BB C write branch and, separately, the duplicated-C parser branch; each corresponding test must fail before restoring the code.

- [ ] **Step 6: Commit Task 2**

```bash
git add src/pagfor/bb_account_return.py tests/test_pagfor_bb_account_return.py README.md docs/pagfor-cobertura.md
git commit -m "feat(pagfor): lê retenções no retorno BB"
```

## Final verification

- [ ] Run the focused suite from Task 2 and inspect its complete result.
- [ ] Start the repository-wide pytest suite. If it exceeds 60 seconds, stop it and report the incomplete global run explicitly.
- [ ] Create a review package, get a fresh reviewer, and resolve Critical/Important findings with test-first fixes.
- [ ] Merge the reviewed branch fast-forward into `master`, push `origin/master`, and verify `master...origin/master` has zero ahead/behind commits.

