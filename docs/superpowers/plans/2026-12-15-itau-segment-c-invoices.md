# Segmento C de faturas SISPAG Itaú Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir que pagamentos em conta do Itaú levem faturas e retenções no segmento C ACBr-compatível.

**Architecture:** Dois modelos imutáveis e específicos do Itaú envolvem um `AccountPayment`, sem modificar seu contrato compartilhado. O escritor Itaú normaliza o invólucro para A/B, serializa C por fatura com o mesmo sequencial e continua delegando trailers à infraestrutura CNAB existente.

**Tech Stack:** Python 3.11+, `dataclasses`, `Decimal`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-itau-segment-c-invoices-design.md`

## Global Constraints

- Não acrescentar faturas a `AccountPayment` nem usar `ItauReturnInvoice` como entrada.
- Aceitar somente `ItauInvoicePayment(payment: AccountPayment, invoices: tuple[ItauInvoice, ...])` no gerador Itaú.
- C usa o mesmo sequencial lógico de A/B; detalhes físicos incluem todos os C, totais financeiros somente A.
- Cada valor C tem 15 posições, aceita no máximo 13 inteiros e somente `nominal_amount` deve ser positivo.
- Recusar mais de 999.995 detalhes antes de gerar registros; não introduzir escritor C em outros bancos.
- Manter bytes de `AccountPayment` e Pix sem segmento C inalterados e documentar homologação Itaú pendente.

## Review Focus

- Uma fatura com retenções zero deve preencher zeros, não espaços; cobrir em Task 2.
- Várias faturas do mesmo pagamento devem repetir a sequência A/B, mas aumentar a contagem física; cobrir em Task 2.
- Um erro na segunda fatura deve devolver diagnóstico atômico com a referência do pagamento; cobrir em Task 2.
- Conta simples e invólucro Itaú podem coexistir, mas Pix deve continuar separado; cobrir em Task 2.
- A proteção de 999.995 detalhes deve ocorrer antes da formatação; cobrir em Task 2 com limite interno reduzido por monkeypatch.

---

### Task 1: Modelos públicos de fatura Itaú

**Files:**

- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_models.py`

**Interfaces:**

- Produces: `ItauInvoice(reference: str, due_date: date, nominal_amount: Decimal, csll: Decimal = Decimal("0"), pis: Decimal = Decimal("0"), income_tax: Decimal = Decimal("0"), iss: Decimal = Decimal("0"), cofins: Decimal = Decimal("0"), discount: Decimal = Decimal("0"), abatement: Decimal = Decimal("0"), other_deductions: Decimal = Decimal("0"), interest: Decimal = Decimal("0"), fine: Decimal = Decimal("0"), other_additions: Decimal = Decimal("0"))`.
- Produces: `ItauInvoicePayment(payment: AccountPayment, invoices: tuple[ItauInvoice, ...])`, exportado por `pagfor` e incluído na união de `PaymentRemittance.payments`.

- [x] **Step 1: Write the failing public-model test**

Adicionar uma fatura com todos os campos e um `ItauInvoicePayment`; afirmar valores, exportação por `pagfor`, inclusão na anotação de `PaymentRemittance` e imutabilidade dos dois modelos.

- [x] **Step 2: Run the test to verify RED**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_models.py -k itau_invoice`

Expected: FAIL porque os modelos ainda não existem.

- [x] **Step 3: Implement the two immutable public dataclasses**

Adicionar as dataclasses ao fim lógico de `models.py`, atualizar a união de `PaymentRemittance`, o import e `__all__` de `pagfor.__init__`, sem validar no construtor.

- [x] **Step 4: Run the model test to verify GREEN**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_models.py -k itau_invoice`

Expected: PASS.

- [x] **Step 5: Commit Task 1**

```powershell
git add src/pagfor/models.py src/pagfor/__init__.py tests/test_pagfor_models.py
git commit -m "feat(pagfor): adiciona faturas do Itau"
```

### Task 2: Escrita e validação do segmento C

**Files:**

- Modify: `src/pagfor/itau.py`
- Modify: `tests/test_pagfor_itau.py`

**Interfaces:**

- Consumes: `ItauInvoice` e `ItauInvoicePayment` da Task 1.
- Produces: `ItauPagForGenerator.generate()` que aceita conta simples e o invólucro de faturas no lote C/20/01, C/20/03 ou C/20/41.

- [x] **Step 1: Write the failing serialization tests**

Criar uma fatura com todos os valores e afirmar o C inteiro de 240 posições, os offsets e a sequência `00001`; criar duas C mais uma conta simples e afirmar ordem A/B/C/C/A/B, trailers `000008` e `000010`, e total financeiro apenas dos A.

- [x] **Step 2: Write the failing validation/limit tests**

Cobrir invólucro sem `AccountPayment`, tupla vazia ou item que não é `ItauInvoice`; data, referência, `nominal_amount` e parcela inválidos na segunda fatura; mistura com Pix; e limite físico reduzido por monkeypatch antes da formatação.

- [x] **Step 3: Run the new tests to verify RED**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_itau.py -k "segment_c or invoice"`

Expected: FAIL porque o tipo ainda é rejeitado ou não produz C.

- [x] **Step 4: Implement `ItauInvoice` normalization and C serialization**

Adicionar em `itau.py` um limite interno de 999.995 detalhes, um normalizador que retorna o `AccountPayment` e a tupla de faturas, e um escritor C específico do Itaú. Validar `payment`, `invoices` e cada campo no momento da geração; usar `_cents` com `allow_zero=True` nas parcelas e `integer_digits=13`; aplicar `_date_field` e `_identifier`; anexar os C após B. Ajustar a homogeneidade para tratar conta simples e invólucro como o mesmo grupo, preservando as regras de modalidade e a referência do A para diagnósticos.

- [x] **Step 5: Run focused tests to verify GREEN**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_itau.py tests/test_pagfor_models.py`

Expected: PASS.

- [x] **Step 6: Commit Task 2**

```powershell
git add src/pagfor/itau.py tests/test_pagfor_itau.py
git commit -m "feat(pagfor): gera segmento C no Itau"
```

### Task 3: Exemplo e documentação de uso

**Files:**

- Modify: `examples/generate_pagfor_itau.py`
- Modify: `tests/test_example_pagfor_itau.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**

- Consumes: `ItauInvoicePayment` da Task 1 e a geração C da Task 2.
- Produces: opção executável `--faturas` e documentação pública do contrato e das limitações.

- [x] **Step 1: Write the failing example test**

Executar o exemplo com `--faturas`, ler o arquivo e afirmar A/B/C, forma 01 e referência de fatura no C.

- [x] **Step 2: Run the example test to verify RED**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_example_pagfor_itau.py -k faturas`

Expected: FAIL porque a opção ainda não existe.

- [x] **Step 3: Implement example and documentation**

Adicionar `--faturas` com dados fictícios, documentar `ItauInvoice`/`ItauInvoicePayment`, os campos C, o fato de os trailers somarem somente A e a necessidade de homologação. Atualizar a matriz de cobertura e esta especificação/plano se um detalhe descoberto durante os testes mudar.

- [x] **Step 4: Run focused documentation/example checks**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests/test_example_pagfor_itau.py tests/test_pagfor_itau.py`

Expected: PASS.

- [x] **Step 5: Commit Task 3**

```powershell
git add examples/generate_pagfor_itau.py tests/test_example_pagfor_itau.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-15-itau-segment-c-invoices-design.md docs/superpowers/plans/2026-12-15-itau-segment-c-invoices.md
git commit -m "docs(pagfor): documenta faturas do Itau"
```

## Pre-flight conflicts

| Tasks | Shared boundary | Resolution |
| --- | --- | --- |
| 1 and 2 | Model names and field order | Task 1 defines the immutable contract; Task 2 consumes it unchanged. |
| 2 and 3 | Generator output | Task 3 only invokes public objects and checks generated bytes. |
| 1–3 | Public compatibility | Existing `AccountPayment` remains untouched; regression tests protect its bytes. |

## Completion

After all tasks: independent review, complete suite with `-p no:cacheprovider`, fast-forward into `master`, repeat the complete suite on `master`, push `origin/master`, and verify synchronization. This implementation remains subject to Itaú homologation.
