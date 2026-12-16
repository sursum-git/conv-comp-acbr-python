# Retorno W1 de FGTS do Banco do Brasil Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor o W1/FGTS estruturado no retorno de arrecadação do Banco do Brasil sem alterar a baixa automática.

**Architecture:** `bb_concession_return` reutilizará o parser e o tipo compartilhados de `_cnab240_fgts`. Cada pagamento continuará preservando W bruto; a nova tupla conterá apenas complementos `W19/01` na ordem física.

**Tech Stack:** Python 3.13, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-bb-fgts-w1-return-design.md`

## Global Constraints

- Não mudar a serialização de remessa nem ativar baixa automática para grupos com W.
- Manter compatibilidade: `raw_w_complements` preserva todos os W como antes.
- Usar o parser comum, sem offsets específicos duplicados no BB.

## Review Focus

- W com segmento 19 mas tributo diferente de `01` não deve aparecer como FGTS estruturado.
- Um W1 precisa permanecer associado apenas ao O imediatamente anterior.
- Um W1 não pode tornar um pagamento liquidado automaticamente.
- A ordem de múltiplos W1 deve acompanhar o arquivo físico.
- A ausência de W deve manter a tupla nova vazia e não alterar o comportamento atual.

---

### Task 1: Projetar W1 no retorno BB

**Files:**
- Modify: `src/pagfor/bb_concession_return.py`
- Modify: `tests/test_pagfor_bb_concession_return.py`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: `_read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None`.
- Produces: `BBConcessionReturnPayment.fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...]`.

- [ ] **Step 1: Write the failing parser behavior test**

```python
def test_exposes_w1_fgts_fields_without_settling_the_bb_group():
    item = parse_bb_concession_return(contents(lot(payment(), fgts_w1()))).batches[0].payments[0]
    assert item.fgts_w1_complements[0].fgts_identifier == "FGTS-001"
    assert not item.is_settled
```

- [ ] **Step 2: Run the focused test to verify it fails**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bb_concession_return.py -k w1 -v`

Expected: FAIL because `BBConcessionReturnPayment` does not expose `fgts_w1_complements`.

- [ ] **Step 3: Add `fgts_w1_complements` in `src/pagfor/bb_concession_return.py`**

Import the shared type/parser, derive the ordered tuple from existing `w_complements`, and pass it into the immutable payment while keeping settlement logic unchanged.

- [ ] **Step 4: Run the focused test to verify it passes**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bb_concession_return.py -k w1 -v`

Expected: PASS.

- [ ] **Step 5: Document and verify regression coverage**

Describe the structured W1 projection and its manual-conciliation boundary in README and the coverage matrix. Run `C:\Python313\python.exe -m pytest tests/test_pagfor_bb_concession_return.py -v`.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-bb-fgts-w1-return-design.md docs/superpowers/plans/2026-12-16-bb-fgts-w1-return.md src/pagfor/bb_concession_return.py tests/test_pagfor_bb_concession_return.py
git commit -m "feat(pagfor): estrutura retorno W1 do BB"
```

## Self-Review

- Spec coverage: a única alteração é a projeção estruturada de W19/01, coberta pela tarefa.
- Step scan: cada passo executa uma ação verificável e mantém o ciclo RED/GREEN.
- Type consistency: a nova tupla usa o tipo já retornado pelo parser comum.
- Review focus: W não-FGTS, associação, ordem, ausência e baixa automática são cobertos nos testes do retorno BB.
- Proportion: uma tarefa para uma extensão pequena do parser, sem transcrever a implementação.
