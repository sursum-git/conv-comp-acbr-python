# PagFor GPS N1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas CNAB 240 Banco do Brasil de GPS, no registro N com complemento N1.

**Architecture:** `GpsPayment` será um modelo público com identificador tipado. O gerador selecionará lote exclusivo serviço `98`, forma `17`, serializará o complemento N1 na continuação do registro N e somará os três valores da GPS.

**Tech Stack:** Python 3, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-pagfor-gps-n1-design.md`

## Global Constraints

- Todo registro CNAB terá 240 caracteres ASCII e CRLF.
- Valores usam `Decimal`, duas casas e limites do layout.
- Entrada inválida retorna diagnóstico com `content=None`.
- Conta, boleto, PIX e DARF não podem alterar resultado.
- Homologação BB permanece obrigatória.

## Review Focus

- Os oito tipos GPS devem gravar o código CNAB correto.
- Competência deve ser `MMAAAA` com mês de `01` a `12`.
- Identificador deve ser numérico e ter no máximo 14 posições.
- Tributo é positivo; outras entidades e atualização aceitam somente zero ou positivo em centavos.
- Lote GPS misturado deve falhar sem conteúdo parcial.

---

### Task 1: Modelo GPS público

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_models.py`

**Interfaces:**
- Produces: `GpsPayment(revenue_code: str, contributor_type: str, contributor_id: str, contributor_name: str, competence: str, tax_amount: Decimal, other_entities_amount: Decimal, monetary_update_amount: Decimal, payment_date: date, payer_reference: str, our_number: str)`.
- Produces: `PaymentRemittance.payments` incluindo `GpsPayment`.

- [ ] Escrever teste RED criando `GpsPayment("2100", "NIT_PIS_PASEP", "12345678901", "Empresa X", "112026", Decimal("100.00"), Decimal("0"), Decimal("0"), date(2026, 12, 20), "gps-1", "nosso-1")` e verificando exportação pública.
- [ ] Executar `python -m pytest tests/test_pagfor_models.py -q`; deve falhar por ausência de `GpsPayment`.
- [ ] Criar dataclass frozen/slotted com a assinatura acima, incluir na união de remessa e em `__all__`; sem lógica fiscal.
- [ ] Executar o teste focado e a suíte completa; ambos devem passar sem avisos.
- [ ] Commit: `feat: add GPS payment model`.

### Task 2: Registro N/N1 e validação GPS

**Files:**
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `GpsPayment` da Task 1.
- Produces: `_gps_segment(payment: GpsPayment, index: int) -> tuple[str, int]`.
- Produces: lote GPS exclusivo, serviço `98`, forma `17`.

- [ ] Escrever testes RED para `9817`, segmento N, receita nas posições 111–116, tipo nas 117–118 e literal `17` nas 133–134.
- [ ] Parametrizar `CNPJ:01`, `CPF:02`, `NIT_PIS_PASEP:03`, `CEI:04`, `NB:06`, `TITLE:07`, `DEBCAD:08` e `REFERENCE:09`; cobrir todos os itens de Review Focus.
- [ ] Executar `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`; deve falhar porque GPS não é aceito.
- [ ] Implementar `_gps_segment`: N comum com movimento `0/00`, referências, nome, data e total; depois receita (6), tipo (2), identificador (14), literal `17`, competência (6), três campos monetários (15 cada), 45 espaços e 10 zeros. Validar antes de retornar conteúdo.
- [ ] Executar o teste focado e a suíte completa; ambos devem passar sem avisos.
- [ ] Commit: `feat: generate Banco do Brasil GPS N1`.

### Task 3: Exemplo, documentação e regressão

**Files:**
- Create: `examples/generate_pagfor_gps_banco_do_brasil.py`
- Modify: `README.md`
- Create: `tests/test_example_pagfor_gps.py`

**Interfaces:**
- Consumes: `GpsPayment`, `PaymentRemittance` e `PagForGenerator`.
- Produces: exemplo com saída opcional `pagfor_gps_bb.cnab`.

- [ ] Escrever teste RED por subprocesso, validando cinco CRLF e linhas de 240 posições.
- [ ] Executar `python -m pytest tests/test_example_pagfor_gps.py -q`; deve falhar porque o exemplo não existe.
- [ ] Criar exemplo usando NIT/PIS/PASEP; documentar serviço `98`, forma `17`, tipos aceitos e homologação BB.
- [ ] Executar `python -m pytest -q -W error`; deve passar.
- [ ] Commit: `docs: add Banco do Brasil GPS example`.

## Self-review

- As três tarefas cobrem interface, layout, oito mapeamentos, validação, exemplo e documentação.
- Todo risco de Review Focus possui teste na Task 2.
- A implementação preserva os fluxos existentes e separa o lote GPS.
