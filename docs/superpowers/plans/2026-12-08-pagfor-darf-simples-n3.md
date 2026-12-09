# PagFor DARF Simples N3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar DARF Simples BB no registro N com complemento N3.

**Architecture:** `DarfSimplesPayment` será público. O gerador produzirá lote exclusivo `9818`, um N físico por pagamento e totalizará principal, multa e juros.

**Tech Stack:** Python, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-pagfor-darf-simples-n3-design.md`

## Global Constraints

- CNAB de 240 ASCII/CRLF, `Decimal`, diagnóstico sem conteúdo parcial.
- Fluxos existentes não mudam; homologação BB obrigatória.

## Review Focus

- Receita deve ser sempre `6106`.
- Percentual aceita duas casas e cabe em cinco posições.
- Receita bruta, principal, multa e juros respeitam centavos e limites.
- CPF/CNPJ e datas inválidos falham.
- Lote misto é rejeitado.

---

### Task 1: Modelo e exportação

**Files:** `src/pagfor/models.py`, `src/pagfor/__init__.py`, `tests/test_pagfor_models.py`.

- [ ] Escrever RED para `DarfSimplesPayment(taxpayer_tax_id, taxpayer_name, period, gross_revenue, percentage, principal_amount, penalty_amount, interest_amount, payment_date, payer_reference, our_number)`.
- [ ] Rodar teste focado e verificar falha.
- [ ] Criar dataclass frozen/slotted, exportar e incluir na união da remessa.
- [ ] Rodar foco e suíte completa; commit `feat: add DARF Simples payment model`.

### Task 2: N/N3 e validações

**Files:** `src/pagfor/banco_do_brasil.py`, `tests/test_pagfor_banco_do_brasil.py`.

- [ ] Escrever RED para cabeçalho `9818`, `6106`, tipo CPF/CNPJ, literal `18`, período, receita bruta, percentual, valores, total e erros.
- [ ] Rodar teste focado e verificar falha.
- [ ] Implementar `_darf_simples_segment` e lote exclusivo; usar receita `6106`, tipo `01` CNPJ/`02` CPF e 21 espaços finais.
- [ ] Cobrir Review Focus, rodar foco e suíte; commit `feat: generate Banco do Brasil DARF Simples N3`.

### Task 3: Exemplo e documentação

**Files:** `examples/generate_pagfor_darf_simples_banco_do_brasil.py`, `tests/test_example_pagfor_darf_simples.py`, `README.md`.

- [ ] Escrever RED por subprocesso para cinco registros de 240 bytes/CRLF.
- [ ] Criar exemplo, documentar `9818`, escopo e homologação.
- [ ] Rodar foco e suíte; commit `docs: add Banco do Brasil DARF Simples example`.
