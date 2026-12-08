# PagFor DARF N2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas CNAB 240 Banco do Brasil para DARF comum por meio do registro N na variante N2.

**Arquitetura** — Um `DarfPayment` imutável entrará na remessa existente. O gerador selecionará um lote exclusivo de DARFs com serviço `98` e forma `16` e produzirá um único registro físico N com o complemento N2 por pagamento. A soma de principal, multa e juros compõe o valor de cada pagamento e é acumulada no trailer do lote. O trailer do arquivo informa as contagens de lotes e registros.

**Tech Stack:** Python 3, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-pagfor-darf-n2-design.md`

## Global Constraints

- Registros CNAB devem conter exatamente 240 caracteres ASCII e terminar em CRLF.
- Valores monetários usam `Decimal`, com duas casas e limites do layout.
- Qualquer entrada inválida retorna diagnóstico e `content=None`.
- Conta, boleto e PIX existentes não podem mudar de resultado.
- Aceitação final depende de homologação do Banco do Brasil.

## Review Focus

- Validar 14 dígitos para CNPJ e 11 para CPF e emitir `01` e `02`, respectivamente, no N2.
- Datas: rejeitar objetos que não sejam `date`, evitando um arquivo com campos de data inválidos.
- Valores: permitir multa/juros zero, mas exigir principal positivo e duas casas decimais.
- Referência: aceitar apenas até 17 dígitos, pois o N2 a preenche com zeros à esquerda.
- Lote misto: rejeitar DARF junto de conta ou boleto, sem conteúdo parcial.

---

### Task 1: Modelo público de DARF

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_models.py`

**Interfaces:**
- Produces: `DarfPayment(revenue_code: str, taxpayer_tax_id: str, taxpayer_name: str, period: date, reference: str, principal_amount: Decimal, penalty_amount: Decimal, interest_amount: Decimal, due_date: date, payment_date: date, payer_reference: str, our_number: str)`.
- Produces: `PaymentRemittance.payments: tuple[AccountPayment | BoletoPayment | DarfPayment, ...]`.

- [ ] **Step 1: Write failing model/export tests**

```python
payment = DarfPayment("0561", "01234567890", "Empresa X", date(2026, 11, 30), "1", Decimal("100.00"), Decimal("0"), Decimal("0"), date(2026, 12, 20), date(2026, 12, 20), "darf-1", "nosso-1")
assert payment.revenue_code == "0561"
assert "DarfPayment" in pagfor.__all__
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run: `python -m pytest tests/test_pagfor_models.py -q`

Expected: FAIL because `DarfPayment` is not exported.

- [ ] **Step 3: Add the frozen, slotted `DarfPayment` dataclass and public export**

Define exactly the fields in the Interfaces block; do not add tax-calculation behavior.

- [ ] **Step 4: Run focused tests and verify pass**

Run: `python -m pytest tests/test_pagfor_models.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/models.py src/pagfor/__init__.py tests/test_pagfor_models.py
git commit -m "feat: add DARF payment model"
```

### Task 2: Serialização CNAB N/N2 e validação

**Files:**
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `DarfPayment` de Task 1.
- Produces: `_darf_segment(payment: DarfPayment, index: int) -> tuple[str, int]`.
- `generate(remittance)` emite o lote DARF com serviço `98`, forma `16` e um registro N com complemento N2 por pagamento.

- [ ] **Step 1: Write failing layout, total, mistura e validação tests**

```python
result = PagForGenerator().generate(replace(remittance, payments=(darf,)))
header, batch, segment_n, subtotal, trailer = result.content.splitlines()
assert batch[:17] == b"00100011C9816003 "
assert segment_n[13:14] == b"N"
assert segment_n[110:116] == b"000561"
assert subtotal[23:41] == b"000000000000010500"
```

Add parameterized failures for non-digit/oversized revenue/reference, invalid taxpayer ID, invalid dates, principal zero/negative/fractional-cent, invalid penalty/interest, and DARF mixed with account or boleto.

- [ ] **Step 2: Run the focused tests and verify failure**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`

Expected: FAIL because DARF is not accepted.

- [ ] **Step 3: Implement N and N2 builders and route DARF-only batches**

Use o tipo `N` na posição 14 e um sequencial por DARF. Serialize os campos comuns com movimento `0/00`, referências `payer_reference` e `our_number`, nome do contribuinte, data de pagamento e total. Na mesma linha, acrescente os campos N2 com receita (6), tipo (`01` para CNPJ ou `02` para CPF), identificador (14), literal `16`, período, referência de 17 dígitos, principal, multa, juros, vencimento, 18 espaços e 10 zeros. Use serviço `98` e forma `16`. Conte um detalhe por DARF e grave a soma financeira no trailer do lote.

- [ ] **Step 4: Run focused tests and verify pass**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/banco_do_brasil.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat: generate Banco do Brasil DARF N2"
```

### Task 3: Exemplo, documentação e regressão

**Files:**
- Create: `examples/generate_pagfor_darf_banco_do_brasil.py`
- Modify: `README.md`
- Create: `tests/test_example_pagfor_darf.py`

**Interfaces:**
- Consumes: `DarfPayment`, `PaymentRemittance` e `PagForGenerator`.
- Produces: exemplo que grava `pagfor_darf_bb.cnab` por argumento de saída opcional.

- [ ] **Step 1: Write a failing example execution test**

```python
completed = subprocess.run([sys.executable, str(example), str(output)], check=True)
assert output.read_bytes().count(b"\r\n") == 5
assert all(len(line) == 240 for line in output.read_bytes().splitlines())
```

- [ ] **Step 2: Run the focused test and verify failure**

Run: `python -m pytest tests/test_example_pagfor_darf.py -q`

Expected: FAIL because the example does not exist.

- [ ] **Step 3: Create the example and document DARF N2 scope**

Use um DARF válido com principal, multa e juros. Documente serviço `98`, forma `16`, um registro físico N com complemento N2 por DARF, `01` para CNPJ e `02` para CPF e a homologação obrigatória com o Banco do Brasil.

- [ ] **Step 4: Run the full test suite and verify pass**

Run: `python -m pytest -q`

Expected: PASS with all existing and DARF tests.

- [ ] **Step 5: Commit**

```bash
git add README.md examples/generate_pagfor_darf_banco_do_brasil.py tests/test_example_pagfor_darf.py
git commit -m "docs: add Banco do Brasil DARF example"
```

## Self-review

- Cobertura: Tasks 1–3 cobrem modelo, layout N/N2, validação, totais, exemplo e documentação do escopo.
- Consistência: `DarfPayment` é definido e exportado antes de ser consumido pelo gerador e pelo exemplo.
- Foco de revisão: os cinco casos listados recebem testes na Task 2.
- Proporção: três tarefas independentes; a segunda concentra a alteração de layout de maior risco.
