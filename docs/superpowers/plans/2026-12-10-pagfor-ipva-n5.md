# PagFor IPVA N5 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar guias IPVA BB em N/N5.

**Architecture:** Um `IpvaPayment` específico é serializado em um único N de 240 posições. O lote exclusivo usa serviço `98` e forma `25`.

**Tech Stack:** Python, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-pagfor-ipva-n5-design.md`

## Global Constraints

- CNAB ASCII, 240 posições e CRLF; erros não geram conteúdo parcial.
- IPVA usa lote exclusivo `9825` e um N físico por guia.
- Não calcular imposto, desconto, vencimento ou parcela; homologação BB é obrigatória.

## Review Focus

- CPF/CNPJ devem gerar `02`/`01`; cobrir layout.
- RENAVAM deve ter até 9 e novo RENAVAM até 12 dígitos; cobrir erro.
- UF, município, placa e opção de pagamento devem obedecer larguras; cobrir erro.
- Valor deve ser Decimal positivo em centavos; cobrir zero/fração inválida.
- Lote misto deve retornar diagnóstico sem conteúdo.

---

### Task 1: Modelo público

**Files:** `src/pagfor/models.py`, `src/pagfor/__init__.py`, `tests/test_pagfor_banco_do_brasil.py`.

**Produces:** `IpvaPayment(revenue_code, taxpayer_tax_id, taxpayer_name, exercise, renavam, state, municipality, plate, payment_option, new_renavam, amount, payment_date, payer_reference, our_number)`.

- [ ] Escrever teste RED de importação/construção do modelo.
- [ ] Executar teste e confirmar ImportError.
- [ ] Implementar dataclass frozen/slotted, união em `PaymentRemittance` e exportação pública.
- [ ] Rodar teste focado e suíte completa; commit `feat: add IPVA payment model`.

### Task 2: Gerador N/N5

**Files:** `src/pagfor/banco_do_brasil.py`, `tests/test_pagfor_banco_do_brasil.py`.

**Produces:** `_ipva_segment(payment: IpvaPayment, index: int) -> tuple[str, int]`.

- [ ] Escrever RED de offsets N5: receita 110:116, tipo/documento 116:132, `25`, exercício, RENAVAM, UF, município, placa, opção, novo RENAVAM, 55 espaços e zeros; testar lote `9825`, trailers, inválidos e lote misto.
- [ ] Confirmar falha antes do código.
- [ ] Implementar serialização e despacho exclusivo; totalizar `amount`.
- [ ] Rodar foco e suíte completa; commit `feat: generate BB IPVA N5 payments`.

### Task 3: Exemplo e README

**Files:** `examples/pagfor_bb_ipva.py`, `README.md`, testes de exemplo.

- [ ] Criar teste RED de execução do exemplo com cinco linhas CNAB.
- [ ] Criar exemplo com dados fictícios e saída opcional; documentar escopo e homologação.
- [ ] Rodar suíte completa; commit `docs: add BB IPVA example`.
