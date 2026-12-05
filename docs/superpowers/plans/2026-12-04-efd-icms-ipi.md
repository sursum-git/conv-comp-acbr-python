# EFD ICMS/IPI 021 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Criar um núcleo Python 3.12+ que gere EFD ICMS/IPI leiaute 021 para períodos de 2027, sem ACBr ou Odoo em runtime.

**Architecture:** Dados normalizados tornam-se registros agrupados por blocos. O gerador seleciona o leiaute pela data final, valida referências e totais, serializa ISO-8859-1 e deriva todos os contadores. Odoo permanece fora desta entrega.

**Tech Stack:** Python 3.12+, dataclasses, decimal, datetime, hashlib e pytest.

**Spec:** docs/superpowers/specs/2026-12-04-efd-icms-ipi-python-design.md

## Global Constraints

- Suportar leiaute 021 para períodos terminados a partir de 2027-01-01; rejeitar anteriores.
- Serializar ISO-8859-1 com CRLF.
- Não depender de ACBr, Odoo, banco ou rede em runtime.
- Derivar envelopes e contadores dos registros emitidos.
- Cobrir NF-e normal, cancelada e devolução; ICMS próprio/ST/DIFAL/FCP; IPI; inventário e ajustes.
- Erro bloqueante retorna diagnósticos e não retorna TXT.

## Review Focus

- Texto Latin-1 preserva acentos e diagnostica caractere não representável — Task 2.
- Período 2026-12-31 falha e 2027-01-31 seleciona 021 — Task 1.
- NF-e cancelada emite C100 sem itens/analíticos inválidos — Task 3.
- Sem movimento ainda emite E100/E110 zerados — Task 4.
- Combinação fiscal desconhecida bloqueia, sem descarte silencioso — Task 6.

---

## File Structure

- pyproject.toml: metadados e pytest.
- src/efd_fiscal/models.py: dataclasses públicas.
- src/efd_fiscal/layout.py: catálogo datado.
- src/efd_fiscal/diagnostics.py: diagnósticos/resultados.
- src/efd_fiscal/formatting.py: campos e codificação.
- src/efd_fiscal/records.py: registros e contadores.
- src/efd_fiscal/blocks/base.py: blocos 0 e 9.
- src/efd_fiscal/blocks/documents.py: bloco C.
- src/efd_fiscal/blocks/assessment.py: bloco E e IPI.
- src/efd_fiscal/blocks/inventory.py: bloco H.
- src/efd_fiscal/generator.py: API pública.

### Task 1: Bootstrap, modelos e seleção do leiaute

**Files:**
- Create: pyproject.toml
- Create: src/efd_fiscal/__init__.py
- Create: src/efd_fiscal/models.py
- Create: src/efd_fiscal/layout.py
- Create: src/efd_fiscal/diagnostics.py
- Test: tests/test_layout.py

**Interfaces:**
- Produces: EfdInput, Establishment, Participant, Product, FiscalDocument, FiscalItem, Assessment, InventorySnapshot, Diagnostic, GenerationResult e select_layout(period_end: date) -> LayoutDefinition.

- [ ] **Step 1: Write the failing test**

~~~python
def test_select_layout_accepts_2027_and_rejects_2026():
    assert select_layout(date(2027, 1, 31)).code == "021"
    with pytest.raises(UnsupportedPeriodError):
        select_layout(date(2026, 12, 31))
~~~

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_layout.py -v
Expected: FAIL because the package and selector do not exist.

- [ ] **Step 3: Implement public dataclasses and select_layout(period_end: date) -> LayoutDefinition**

Use Decimal for money and quantities. Make establishment, period, documents, assessment and inventory explicit fields of EfdInput; model cancelled/return states as enums.

- [ ] **Step 4: Run test to verify it passes**

Run: pytest tests/test_layout.py -v
Expected: PASS.

- [ ] **Step 5: Commit**

Run: git add pyproject.toml src/efd_fiscal tests/test_layout.py
Run: git commit -m "feat: add dated EFD input model"

### Task 2: Formatação, serializador e envelopes

**Files:**
- Create: src/efd_fiscal/formatting.py
- Create: src/efd_fiscal/records.py
- Create: src/efd_fiscal/blocks/__init__.py
- Create: src/efd_fiscal/blocks/base.py
- Test: tests/test_formatting.py
- Test: tests/test_envelopes.py

**Interfaces:**
- Produces: format_field(value) -> str, serialize_record(code, fields) -> str, serialize_bytes(records) -> bytes e build_envelopes(records) -> list[Record].

- [ ] **Step 1: Write the failing test**

~~~python
def test_serializer_returns_latin1_crlf_and_diagnoses_unencodable_text():
    assert serialize_bytes([Record("0005", ("Ceará",))]) == b"|0005|Cear\xe1|\r\n"
    assert diagnostic_for("𝛼").code == "UNENCODABLE_TEXT"
~~~

Also assert 9900, 9990 and 9999 use the final sequence.

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_formatting.py tests/test_envelopes.py -v
Expected: FAIL because serializers do not exist.

- [ ] **Step 3: Implement formatting and envelopes**

Use DDMMAAAA, comma decimal without grouping, empty fields for None, final delimiters, CRLF and ISO-8859-1. Generate all openings, closings and counts from final records.

- [ ] **Step 4: Run test to verify it passes**

Run: pytest tests/test_formatting.py tests/test_envelopes.py -v
Expected: PASS.

- [ ] **Step 5: Commit**

Run: git add src/efd_fiscal/formatting.py src/efd_fiscal/records.py src/efd_fiscal/blocks tests/test_formatting.py tests/test_envelopes.py
Run: git commit -m "feat: serialize EFD records and envelopes"

### Task 3: Bloco 0 e Bloco C NF-e

**Files:**
- Create: src/efd_fiscal/blocks/documents.py
- Modify: src/efd_fiscal/blocks/base.py
- Test: tests/test_block_0.py
- Test: tests/test_block_c.py

**Interfaces:**
- Consumes: EfdInput.
- Produces: build_block_0(data: EfdInput) -> list[Record] e build_block_c(data: EfdInput) -> list[Record].

- [ ] **Step 1: Write the failing test**

~~~python
def test_cancelled_nfe_emits_c100_without_c170_or_c190():
    records = build_block_c(input_with_cancelled_nfe())
    assert codes(records) == ["C001", "C100", "C990"]
~~~

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_block_0.py tests/test_block_c.py -v
Expected: FAIL because block builders do not exist.

- [ ] **Step 3: Implement 0000, 0005, 0100, 0150, 0190, 0200, C001, C100, C170, C190, C197 and closings**

Derive unique master data from items; preserve chronological order. Model ICMS own/ST/DIFAL/FCP and IPI explicitly. Emit C197 only for supplied document adjustments.

- [ ] **Step 4: Run test to verify it passes**

Run: pytest tests/test_block_0.py tests/test_block_c.py -v
Expected: PASS.

- [ ] **Step 5: Commit**

Run: git add src/efd_fiscal/blocks/base.py src/efd_fiscal/blocks/documents.py tests/test_block_0.py tests/test_block_c.py
Run: git commit -m "feat: add EFD master data and NF-e blocks"

### Task 4: Bloco E, ICMS, IPI e ajustes

**Files:**
- Create: src/efd_fiscal/blocks/assessment.py
- Test: tests/test_block_e.py

**Interfaces:**
- Consumes: EfdInput.assessment.
- Produces: build_block_e(data: EfdInput) -> list[Record].

- [ ] **Step 1: Write the failing test**

~~~python
def test_no_movement_still_emits_zero_assessment():
    assert codes(build_block_e(input_without_movement())) == ["E001", "E100", "E110", "E990"]
~~~

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_block_e.py -v
Expected: FAIL because Block E does not exist.

- [ ] **Step 3: Implement E001, E100, E110, E111, E112, E113, E115, E116, E500, E510, E520, E530, E531 and E990**

Permit zero only with explicit no-movement state. Require IPI records for industrial/equated establishments that declare IPI activity.

- [ ] **Step 4: Run test to verify it passes**

Run: pytest tests/test_block_e.py -v
Expected: PASS.

- [ ] **Step 5: Commit**

Run: git add src/efd_fiscal/blocks/assessment.py tests/test_block_e.py
Run: git commit -m "feat: add ICMS and IPI assessment records"

### Task 5: Bloco H, inventário

**Files:**
- Create: src/efd_fiscal/blocks/inventory.py
- Test: tests/test_block_h.py

**Interfaces:**
- Consumes: EfdInput.inventory.
- Produces: build_block_h(data: EfdInput) -> list[Record].

- [ ] **Step 1: Write the failing test**

~~~python
def test_inventory_snapshot_groups_h010_under_h005():
    records = build_block_h(input_with_inventory())
    assert codes(records) == ["H001", "H005", "H010", "H990"]
~~~

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_block_h.py -v
Expected: FAIL because Block H does not exist.

- [ ] **Step 3: Implement H001, H005, H010 and H990**

Require inventory date equal to period end and product/unit references to exist in Block 0.

- [ ] **Step 4: Run test to verify it passes**

Run: pytest tests/test_block_h.py -v
Expected: PASS.

- [ ] **Step 5: Commit**

Run: git add src/efd_fiscal/blocks/inventory.py tests/test_block_h.py
Run: git commit -m "feat: add EFD inventory records"

### Task 6: Gerador, validação cruzada e fixture completo

**Files:**
- Create: src/efd_fiscal/generator.py
- Modify: src/efd_fiscal/__init__.py
- Create: tests/fixtures/efd_021_full.txt
- Create: tests/fixtures/README.md
- Test: tests/test_generator.py
- Test: tests/test_validation.py

**Interfaces:**
- Consumes: EfdInput.
- Produces: EfdFiscalGenerator.generate(data: EfdInput) -> GenerationResult.

- [ ] **Step 1: Write the failing tests**

~~~python
def test_generator_returns_latin1_layout_021_file_and_sha256():
    result = EfdFiscalGenerator().generate(full_input())
    assert result.content == fixture_bytes("efd_021_full.txt")
    assert result.errors == ()

def test_unknown_tax_combination_blocks_export():
    result = EfdFiscalGenerator().generate(input_with_unknown_tax())
    assert result.content is None
    assert result.errors[0].code == "UNSUPPORTED_TAX_COMBINATION"
~~~

- [ ] **Step 2: Run test to verify it fails**

Run: pytest tests/test_generator.py tests/test_validation.py -v
Expected: FAIL because the generator does not exist.

- [ ] **Step 3: Implement EfdFiscalGenerator.generate(data: EfdInput) -> GenerationResult**

Select dated layout, validate references/totals/periods, build normative order, add Block 9 after other blocks, serialize and SHA-256 hash. Aggregate input diagnostics rather than raising for fiscal-data errors.

- [ ] **Step 4: Run all automated tests**

Run: pytest -v
Expected: PASS.

- [ ] **Step 5: Validate a fixture in PVA 6.2.0 and document outcome**

Record PVA version, date and expected warnings in tests/fixtures/README.md. Do not represent structural validation as fiscal approval.

- [ ] **Step 6: Commit**

Run: git add src/efd_fiscal tests
Run: git commit -m "feat: generate validated EFD ICMS IPI files"

## Self-Review

- Spec coverage: Tasks 1–6 cover core, layout selection, ISO-8859-1, blocks 0/C/E/H/9, fiscal scenarios, diagnostics and PVA verification. Odoo integration stays deferred.
- Type consistency: each block consumes EfdInput and returns list[Record]; only the generator returns GenerationResult.
- Review focus: every listed failure mode has an owning task and concrete test.
- Proportion: file boundaries, interfaces and test evidence are defined without embedding implementation bodies.
