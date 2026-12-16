# Retorno de extrato CNAB-240 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar retorno de extrato/conciliação CNAB-240 Segmento E, de conferência, por perfil público explícito.

**Architecture:** Um módulo compartilhado implementa a máquina de estados de extrato e recebe um perfil público de banco. Não há wrappers ou constantes bancárias sem contrato de retorno; modelos próprios separam saldo/lançamentos de retornos de pagamentos e não confundem o documento de E com a área reservada do trailer.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-statement-return-design.md`

## Global Constraints

- Aceitar apenas `0 -> 1[E/04/40] -> 3E+ -> 5 -> 9`.
- Preservar documento E.202–240 integralmente; não chamar `_occurrences` nele.
- Validar o trailer E em 171–176, não em 18–23.
- Preservar zeros à esquerda de agência e conta.
- Não expor baixa automática, `is_settled` ou homologação bancária.

## Review Focus

- Documento de E que pareça ocorrência deve permanecer íntegro; `test_preserves_all_thirty_nine_document_positions_without_occurrence_parsing` cobre a fronteira.
- Contagem de lote do extrato fica em 171–176; `test_rejects_statement_trailer_with_wrong_record_count` evita reutilizar o trailer de pagamentos.
- Lote sem E é rejeitado; `test_rejects_statement_batch_without_segment_e` protege esse caso.
- Débitos/créditos devem bater os totais do trailer; `test_rejects_totals_inconsistent_with_debit_and_credit_entries` cobre ambos os lados.
- Ctrl-Z interno deve ser rejeitado; `test_rejects_nonterminal_ctrl_z_in_statement_return` fixa o limite físico.

---

### Task 1: Parser Segmento E e perfis iniciais

**Files:**
- Create: `src/pagfor/_acbr_statement_return.py`
- Create: `tests/test_pagfor_acbr_statement_return.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_read_rows`, `_read_lots`, `_read_date`, `_read_amount` e `_positive_digits` de `src/pagfor/_cnab240_return.py`.
- Produces: `AcbrStatementProfile`, `AcbrStatementAccount`, `AcbrStatementEntry`, `AcbrStatementBatch`, `AcbrStatementReturn` e `parse_acbr_statement_return`.

- [x] **Step 1: Write the failing tests**

Build literal 240-byte fixtures for records 0/1/E/5/9. Cover source-derived
version combinations with form 40, all positional E fields, leading-zero
account data, document positions 202–240, multiple lots, Ctrl-Z, strict
envelope/sequence/profile failures, trailer count 171–176, identity shared by
header/E/trailer, debit/credit totals and file account count.

- [x] **Step 2: Run the focused tests to verify RED**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_acbr_statement_return.py`

Expected: FAIL because the parser and public exports do not exist.

- [x] **Step 3: Implement models, parser and public exports**

Implement the profile-driven strict parser using shared physical CNAB helpers.
Keep Segment E document and the reserved H5 tail raw, without treating them as
payment occurrences.

- [x] **Step 4: Run the focused tests to verify GREEN**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_acbr_statement_return.py`

Expected: PASS.

- [x] **Step 5: Document compatibility and limits**

Document the public API, no-settlement boundary and need for a real bank
fixture before production use.

- [x] **Step 6: Run the complete suite and commit**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS. Commit with `feat(pagfor): lê extrato CNAB240 base ACBr`.
