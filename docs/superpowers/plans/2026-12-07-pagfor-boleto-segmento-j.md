# PagFor Boleto Segmento J Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas CNAB 240 do Banco do Brasil para boletos de outros bancos com Segmentos J e J52 convencional.

**Architecture:** O domínio PagFor ganhará modelos imutáveis de boleto e das partes identificadas no J52. O adaptador BB selecionará um lote homogêneo: Segmento A existente ou lote de boletos serviço 98/forma 31; a serialização J/J52 reutilizará os auxiliares fixos e o contrato de diagnósticos atual.

**Tech Stack:** Python 3.12+, dataclasses, Decimal, biblioteca padrão e pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-pagfor-boleto-segmento-j-design.md`

## Global Constraints

- Aceitar somente boletos de outros bancos: código de barras com 44 dígitos e prefixo diferente de 001.
- Um lote por remessa, serviço 98 e forma de lançamento 31 para boleto.
- Cada boleto gera Segmento J e J52 convencional; PIX/J52 não está neste escopo.
- Não misturar `AccountPayment` e `BoletoPayment`.
- Manter ASCII/maiúsculas, CRLF, registros de 240 posições, `Decimal` e `content=None` em erros.

## Review Focus

- Código de barras com 43, 45 ou 001+41 dígitos deve retornar diagnóstico, sem conteúdo.
- O total do trailer deve somar `payment_amount`, não valor do título, desconto ou acréscimo.
- Desconto e acréscimo zero devem ser válidos; valores negativos ou fração de centavo devem falhar.
- J52 deve representar partes do boleto convencional e não permitir chave/TXID PIX.
- Mistura de pagamentos em conta e boletos deve retornar diagnóstico antes de emitir linhas.

---

### Task 1: Modelos de boleto e J52 convencional

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_models.py`

**Interfaces:**
- Produces: `IdentifiedParty(name: str, tax_id: str)` e `BoletoPayment(barcode: str, beneficiary_name: str, due_date: date, title_amount: Decimal, discount: Decimal, addition: Decimal, payment_date: date, payment_amount: Decimal, payer_reference: str, our_number: str, payer: IdentifiedParty, beneficiary: IdentifiedParty)`.
- Consumes: tipos públicos atuais e `PaymentRemittance.payments` como tupla heterogênea apenas no tipo; geração imporá homogeneidade.

- [ ] **Step 1: Escrever testes de construção e imutabilidade para `IdentifiedParty` e `BoletoPayment`.**

Cobrir boleto com código de barras de 44 dígitos, partes CPF/CNPJ e `Decimal("0.00")` em desconto/acréscimo.

- [ ] **Step 2: Executar os testes e confirmar falha de importação.**

Run: `python -m pytest tests/test_pagfor_models.py -q`
Expected: FAIL por símbolos públicos ausentes.

- [ ] **Step 3: Adicionar as dataclasses imutáveis e exportá-las.**

Não adicionar atributos de PIX, QR ou J52 PIX; as partes representam somente pagador e beneficiário do boleto convencional.

- [ ] **Step 4: Executar os testes específicos e a suíte completa.**

Run: `python -m pytest tests/test_pagfor_models.py -q; python -m pytest -q`
Expected: PASS.

- [ ] **Step 5: Commit.**

```bash
git add src/pagfor/models.py src/pagfor/__init__.py tests/test_pagfor_models.py
git commit -m "Add PagFor boleto payment models"
```

### Task 2: Lote de boletos Banco do Brasil

**Files:**
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `BoletoPayment`, `IdentifiedParty` e `PaymentRemittance` da Tarefa 1.
- Produces: `PagForGenerator.generate` capaz de serializar remessa homogênea de boletos com 0, 1, J, J52, 5 e 9.

- [ ] **Step 1: Escrever teste de boleto de outro banco válido.**

Fixar instante de geração e conferir seis linhas CRLF de 240 caracteres, serviço 98, forma 31, J com barra de 44 dígitos, J52 com CPF/CNPJ das partes, trailer com `payment_amount` e contadores incluindo J52.

- [ ] **Step 2: Executar o teste e confirmar falha por tipo não suportado.**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`
Expected: FAIL pelo boleto ainda não ser serializado.

- [ ] **Step 3: Implementar seleção de lote e os Segmentos J/J52.**

Usar serviço `98` e forma `31`; reutilizar `_record`, normalização e diagnósticos existentes. Os trailers devem contar registros físicos e totalizar somente pagamentos J.

- [ ] **Step 4: Executar o teste de boleto.**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`
Expected: PASS.

- [ ] **Step 5: Escrever e executar testes de erros.**

Cobrir barra inválida/001, `payment_amount` negativo ou com fração de centavo, desconto/acréscimo negativos, mistura A/J, e confirmar `content is None`/diagnóstico em cada caso.

- [ ] **Step 6: Executar a suíte completa.**

Run: `python -m pytest -q`
Expected: PASS.

- [ ] **Step 7: Commit.**

```bash
git add src/pagfor/banco_do_brasil.py tests/test_pagfor_banco_do_brasil.py
git commit -m "Add Banco do Brasil boleto remittance"
```

### Task 3: Exemplo e documentação de boleto

**Files:**
- Create: `examples/generate_pagfor_boleto_banco_do_brasil.py`
- Create: `tests/test_example_pagfor_boleto.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: somente a API pública `pagfor` com `BoletoPayment`.
- Produces: exemplo que grava `boletos_bb.rem` no diretório corrente e documentação de escopo.

- [ ] **Step 1: Escrever teste de execução isolada do exemplo.**

Verificar criação de `boletos_bb.rem`, seis linhas de 240 caracteres, presença de J/J52 e banco diferente de 001 no Segmento J.

- [ ] **Step 2: Executar e confirmar falha porque o exemplo não existe.**

Run: `python -m pytest tests/test_example_pagfor_boleto.py -q`
Expected: FAIL por arquivo ausente.

- [ ] **Step 3: Implementar o exemplo sem fixtures de teste e atualizar README.**

Usar boleto fictício externo, partes identificadas e instante fixo; só gravar conteúdo quando não houver diagnósticos. Declarar explicitamente que PIX/J52 e tributos ainda são futuros.

- [ ] **Step 4: Executar testes, exemplo e suíte completa.**

Run: `python -m pytest -q; python examples/generate_pagfor_boleto_banco_do_brasil.py`
Expected: PASS e criação de `boletos_bb.rem`.

- [ ] **Step 5: Remover o artefato gerado e commit.**

```bash
Remove-Item -LiteralPath boletos_bb.rem
git add examples/generate_pagfor_boleto_banco_do_brasil.py tests/test_example_pagfor_boleto.py README.md
git commit -m "Document PagFor boleto example"
```

## Self-review

- Cada requisito do desenho é coberto por uma das três tarefas.
- PIX/J52 e tributos não aparecem nos modelos nem no gerador desta entrega.
- As interfaces de Task 2 e 3 consomem somente símbolos produzidos na tarefa anterior.
- Cada risco de Review Focus é coberto explicitamente pelos testes da Tarefa 2.
