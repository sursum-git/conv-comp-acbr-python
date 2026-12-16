# Segmento 5 de remessa Bradesco Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir que uma remessa Multipag Bradesco anexe o segmento 5 validado a pagamentos em conta e boletos externos.

**Architecture:** Um par de dataclasses exclusivo do Bradesco mantém o complemento opt-in separado dos pagamentos genéricos. O gerador desempacota o complemento, reutiliza A/B/C/J/J52/J53 e acrescenta o registro 5 na sequência física correta, com pré-validação de limites e modalidades.

**Tech Stack:** Python 3.13, dataclasses, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-15-bradesco-segment5-remittance-design.md`

## Global Constraints

- Não adicionar dependências externas.
- Não alterar bytes das remessas existentes quando o invólucro não é usado.
- Não declarar homologação ou liquidação bancária como concluída.
- Aceitar somente conta Bradesco 01/03 e boleto convencional externo 31.
- Preservar o limite de 99.999 detalhes físicos e totalizar financeiramente apenas A/J.

## Review Focus

- Um complemento judicial em TED com finalidade diferente de `00100` deve falhar; coberto na Task 1.
- Um `BradescoSegment5Payment` vazio não pode gerar uma linha sem efeito; coberto na Task 1.
- A soma de A/B/C*/5 não pode ultrapassar o limite físico antes de cabeçalhos; coberto na Task 2.
- J53 DDA deve preceder 5, mantendo sequências e total de J; coberto na Task 2.
- Pix, boleto próprio, tributo e manutenção encapsulados devem ser rejeitados sem arquivo parcial; coberto na Task 2.

---

### Task 1: Modelo público e serializador do segmento 5

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `src/pagfor/bradesco.py`
- Test: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Produces: `BradescoSegment5` e `BradescoSegment5Payment` públicos.
- Produces: `_segment_5(segment_5: BradescoSegment5, sequence: int, payment: AccountPayment | BoletoPayment, form: str) -> str`.

- [ ] **Step 1: Write the failing model and positional serialization tests**

```python
segment = BradescoSegment5("123", "091530", "100", "200", "uso", "1", "NF-1", "A", date(2026, 12, 1))
wrapped = BradescoSegment5Payment(payment, segment)
assert line[8:14] == "00003" + "5"
assert line[17:135] == expected_common_fields
```

Add a TED `00100` example asserting fields 136--205, and parametrized failures for blank complement, numeric widths, document type outside `001`--`005`, invalid date, PIS/PASEP nonnumeric and judicial data outside TED judicial.

- [ ] **Step 2: Run test to verify it fails**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -k segment5 -v`
Expected: FAIL because the public models and writer do not exist.

- [ ] **Step 3: Implement models and `_segment_5`**

Add frozen/slotted dataclasses in `models.py`, export them in `__init__.py`, and build the exact 240-byte record in `bradesco.py`. Format list, time and codes as numeric fields; pad textual fields according to the Bradesco layout; emit judicial tail only for form 03/TED purpose `00100` and blanks for a form 31 title.

- [ ] **Step 4: Run focused tests to verify they pass**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -k segment5 -v`
Expected: PASS.

- [ ] **Step 5: Commit the model and serializer**

```bash
git add -- src/pagfor/models.py src/pagfor/__init__.py src/pagfor/bradesco.py tests/test_pagfor_bradesco.py
git commit -m "feat(pagfor): adiciona segmento 5 Bradesco"
```

### Task 2: Integração, ordem física e limites

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Test: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: `BradescoSegment5Payment(payment, segment_5)` e `_segment_5` da Task 1.
- Produces: `BradescoPagForGenerator.generate()` com suporte opt-in a `A/B/C*/5` e `J/J52/J53?/5`.

- [ ] **Step 1: Write failing integration tests**

```python
assert [row[13] for row in details] == ["A", "B", "C", "5"]
assert subtotal[17:23] == "000006"
assert subtotal[23:41] == original_total

assert [row[13:19] for row in boleto_details] == ["J000", "J 0052", "J 0053", "5".ljust(6)]
```

Cover nested retention, external boleto form 31 with and without DDA, unchanged unwrapped output, atomic rejection of unsupported wrapped types, and an injected low physical-record limit before company formatting.

- [ ] **Step 2: Run integration tests to verify they fail**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -k "segment5 or retention" -v`
Expected: FAIL because wrappers are not unwrapped or appended.

- [ ] **Step 3: Integrate wrapper unwrapping and physical-detail preflight**

Unwrap only at the Bradesco boundary, retain current dispatch on the base payment, append 5 after all existing complements, and count its physical record before headers. Reuse `_append_j53` for DDA and reject every modality excluded by the spec with a diagnostic tied to the original payment reference.

- [ ] **Step 4: Run focused tests to verify they pass**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -k "segment5 or retention or dda" -v`
Expected: PASS.

- [ ] **Step 5: Commit integration**

```bash
git add -- src/pagfor/bradesco.py tests/test_pagfor_bradesco.py
git commit -m "feat(pagfor): integra segmento 5 Bradesco"
```

### Task 3: Cobertura pública e regressão

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Test: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: API pública das Tasks 1--2.
- Produces: documentação de uso e limites de homologação do segmento 5.

- [ ] **Step 1: Write a public-import smoke test**

```python
from pagfor import BradescoSegment5, BradescoSegment5Payment
assert BradescoSegment5Payment(payment, segment).segment_5 == segment
```

- [ ] **Step 2: Run the API smoke test to verify the expected surface**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -k segment5 -v`
Expected: PASS after Tasks 1--2; use it as a public-import regression.

- [ ] **Step 3: Document usage, supported forms and non-homologation**

Add a concise construction example and state the permitted forms, sequence placement, judicial rule and production-homologation requirement. Update the coverage matrix from return-only to remittance plus return reading.

- [ ] **Step 4: Run focused and complete regression**

Run: `C:\Python313\python.exe -m pytest tests/test_pagfor_bradesco.py -v`
Expected: PASS.

Run: `C:\Python313\python.exe -m pytest -q`
Expected: PASS.

- [ ] **Step 5: Commit documentation and verification changes**

```bash
git add -- README.md docs/pagfor-cobertura.md tests/test_pagfor_bradesco.py
git commit -m "docs(pagfor): documenta segmento 5 Bradesco"
```

## Self-review

- Spec coverage: Tasks 1--2 cover public models, byte positions, supported forms, judicial constraints, wrapper nesting, physical ordering and totals. Task 3 covers public guidance and the homologation limit.
- Type consistency: Task 1 defines the exact models consumed by Task 2; all generation continues through `BradescoPagForGenerator.generate()`.
- Review focus: each of the five failure modes is assigned to Tasks 1 or 2.
- Proportion: three independently testable tasks separate API/record layout, integration mechanics and public documentation.
