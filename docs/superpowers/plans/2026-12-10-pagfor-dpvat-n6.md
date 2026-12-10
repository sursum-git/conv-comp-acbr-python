# PagFor DPVAT N6 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or executing-plans.

**Goal:** Gerar DPVAT BB em N/N6.
**Spec:** `docs/superpowers/specs/2026-12-10-pagfor-dpvat-n6-design.md`

### Task 1: Modelo e N6
- RED: importar e construir `DpvatPayment(revenue_code, taxpayer_tax_id, taxpayer_name, exercise, renavam, state, municipality, plate, new_renavam, amount, payment_date, payer_reference, our_number)`.
- GREEN: dataclass pública frozen/slotted, despacho exclusivo `9827`, N6 com literal `27` e opção fixa `5`, validações/offsets/totais/lote misto.
- Rodar suíte; commit `feat: generate BB DPVAT N6 payments`.

### Task 2: Exemplo e documentação
- Criar `examples/pagfor_bb_dpvat.py`, teste de cinco linhas CNAB e README com limites/homologação.
- Rodar suíte; commit `docs: add BB DPVAT example`.
