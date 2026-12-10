# PagFor Banco do Brasil — DARJ N8 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar pagamentos DARJ do Rio de Janeiro no CNAB 240 do Banco do Brasil, com segmento N e complemento N8.

**Architecture:** Um novo modelo imutável guarda os campos próprios da guia DARJ. O gerador BB escolhe um lote exclusivo de serviço `98`, forma `21`, e produz um único segmento N de 240 posições, cujo final é o complemento N8 estadual, reutilizando validadores existentes.

**Tech Stack:** Python 3, `dataclasses`, `Decimal`, `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-09-pagfor-darj-n8-design.md`

## Global Constraints

- Cada registro deve ter 240 caracteres ASCII e a remessa deve terminar com CRLF.
- O gerador deve devolver diagnóstico e nunca conteúdo parcial quando os dados forem inválidos.
- DARJ exige lote exclusivo, serviço `98` e forma de lançamento `21`.
- O total é principal + atualização monetária + mora + multa; cálculos tributários não fazem parte do componente.
- Homologação no Banco do Brasil continua obrigatória antes de produção.

## Review Focus

- CPF e CNPJ devem produzir os identificadores `02` e `01` no N8; cobrir no teste do layout.
- A inscrição estadual deve ter exatamente 8 dígitos; cobrir rejeição sem conteúdo.
- O período/parcela deve ser MMAAAA com mês entre 01 e 12; cobrir rejeição sem conteúdo.
- Valores zero em atualização, mora e multa devem ser aceitos, mas principal deve ser positivo; cobrir ambos os casos.
- DARJ misturado a qualquer outro tipo de pagamento deve falhar sem conteúdo; cobrir no teste de lote.

---

### Task 1: Modelo e exportação de DARJ

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Test: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `Decimal`, `date` e `PaymentRemittance` existentes.
- Produces: `DarjPayment` com `revenue_code`, `taxpayer_tax_id`, `taxpayer_name`, `state_registration`, `origin_document`, `principal_amount`, `monetary_update_amount`, `mora_amount`, `penalty_amount`, `due_date`, `period_or_installment`, `payment_date`, `payer_reference`, `our_number`.

- [ ] **Step 1: Escrever o teste que importa e constrói `DarjPayment`**

```python
from pagfor import DarjPayment

payment = DarjPayment("123456", "01234567000189", "Empresa", "12345678", "1", Decimal("10.00"), Decimal("0"), Decimal("0"), Decimal("0"), date(2026, 12, 20), "122026", date(2026, 12, 18), "DARJ-1", "1")
assert payment.state_registration == "12345678"
```

- [ ] **Step 2: Rodar o teste para verificar que falha**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest tests/test_pagfor_banco_do_brasil.py -q -W error`

Expected: FAIL ao importar `DarjPayment`.

- [ ] **Step 3: Implementar e exportar `DarjPayment`**

Adicionar a dataclass congelada com slots em `models.py`, incluí-la na união de `PaymentRemittance.payments` e exportá-la no pacote público.

- [ ] **Step 4: Rodar o teste para verificar que passa**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest tests/test_pagfor_banco_do_brasil.py -q -W error`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/models.py src/pagfor/__init__.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat: add DARJ payment model"
```

### Task 2: Segmentos N e N8 e lote exclusivo

**Files:**
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `DarjPayment` da Task 1.
- Produces: `_darj_segment(payment: DarjPayment, index: int) -> tuple[str, int]` e suporte a DARJ em `_build`.

- [ ] **Step 1: Escrever testes de layout e de validação DARJ**

```python
assert batch[:17] == "00100011C9821003 "
assert detail[:17] == "0010001300001N000"
assert subtotal[17:41] == "000003000000000000001000"
assert_error(replace(remittance, payments=(darj, remittance.payments[0])), "payments", darj.payer_reference)
```

Validar os offsets do N8: receita 110:116, tipo 116:118, documento 118:132, inscrição estadual 132:140, origem 140:156, principal 156:171, atualização 171:186, mora 186:201, multa 201:216, vencimento 216:224, período 224:230 e zeros 230:240. Cobrir CPF, inscrição estadual inválida, período inválido e valores opcionais zero.

- [ ] **Step 2: Rodar os testes para verificar que falham**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest tests/test_pagfor_banco_do_brasil.py -q -W error`

Expected: FAIL porque DARJ ainda não é reconhecido pelo gerador.

- [ ] **Step 3: Implementar `_darj_segment` e o despacho da remessa**

No segmento N, preencher referência, nosso número, contribuinte, data de pagamento e total. Nas posições N8 do mesmo registro, usar os validadores `_digits`, `_tax_id`, `_cents`, `_date_field` e `_record`; exigir período MMAAAA com mês de 01 a 12 e principal positivo. Acrescentar `DarjPayment` aos tipos válidos, selecionar serviço `98` e forma `21`, acrescentar um único registro físico por guia e rejeitar lotes mistos com a mensagem específica de DARJ.

- [ ] **Step 4: Rodar os testes para verificar que passam**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest tests/test_pagfor_banco_do_brasil.py -q -W error`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/banco_do_brasil.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat: generate BB DARJ N8 payments"
```

### Task 3: Exemplo e documentação pública

**Files:**
- Create: `examples/pagfor_bb_darj.py`
- Modify: `README.md`
- Test: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `DarjPayment`, `PaymentRemittance` e `PagForGenerator` públicos.
- Produces: Exemplo executável que grava uma remessa DARJ e documentação de suporte, limitações e homologação.

- [ ] **Step 1: Escrever teste de integração para remessa DARJ completa**

```python
result = PagForGenerator().generate(replace(remittance, payments=(darj,)))
assert result.errors == ()
assert len(result.content.splitlines()) == 5
```

- [ ] **Step 2: Rodar o teste para confirmar o comportamento vigente**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest tests/test_pagfor_banco_do_brasil.py -q -W error`

Expected: PASS.

- [ ] **Step 3: Criar o exemplo e documentar DARJ**

Criar o exemplo com `Decimal` e datas explícitas, gravando `pagfor_bb_darj.rem`; acrescentar à tabela de recursos, ao fluxo de uso e às restrições do README que apenas serializa a guia e requer homologação BB.

- [ ] **Step 4: Rodar a suíte completa**

Run: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.superpowers\\sdd\\2026-12-04-efd-icms-ipi\\test-deps;src'; python -m pytest -q -W error`

Expected: PASS sem regressões.

- [ ] **Step 5: Commit**

```bash
git add README.md examples/pagfor_bb_darj.py tests/test_pagfor_banco_do_brasil.py
git commit -m "docs: add DARJ remittance example"
```
