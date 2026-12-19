# Folha Salarial Convencional Itaú Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar folha salarial convencional Itaú no lote exclusivo `C/30/01/040`, A-only e no perfil de trailer do ACBr.

**Architecture:** Um wrapper público `ItauPayrollPayment` separará a intenção de folha do fornecedor comum. O gerador reutilizará a validação de conta interna, o segmento A e o fechamento salarial já aplicados ao Cartão Salário, preservando sua forma `60` e sem introduzir campos contratuais de demonstrativo ou holerite.

**Tech Stack:** Python, dataclasses, pytest, CNAB 240 SISPAG.

**Spec:** `docs/superpowers/specs/2026-12-20-itau-conventional-payroll-design.md`

## Global Constraints

- Criar somente `ItauPayrollPayment(payment: AccountPayment)` como nova API pública.
- Emitir exclusivamente `341/C/30/01/040`, A-only e trailer ACBr de quatro totais de 14 posições.
- Aceitar banco `341`, câmara `000`, conta-corrente (`None` ou `"01"`), sem TED/DOC/ISPB/conta de pagamento.
- Não misturar folha convencional, Cartão Salário ou fornecedores no mesmo lote.
- Não implementar B/C/D/E/F, `1707`/`HPxx`, manutenção, retorno ou baixa automática.
- Manter arquivo `081` de compatibilidade atual e documentar a divergência do manual `080`/trailer.
- Homologação do convênio continua obrigatória.

## Review Focus

- Uma conta externa, poupança, Pix, TED ou DOC não pode cair no lote salarial.
- A forma deve permanecer `01`, mesmo com CPF/CNPJ coincidente entre empregado e empresa.
- O trailer precisa manter quatro campos de 14 posições, não o trailer comum de fornecedores.
- O grupo de folha não pode receber faturas C, Cartão Salário ou pagamento fornecedor por efeito colateral.
- `generate_batches((remittance,))` deve preservar exatamente os bytes do lote salarial.

---

### Task 1: Modelo público e contrato vermelho

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_models.py`
- Modify: `tests/test_pagfor_itau.py`

**Interfaces:**
- Produces: `ItauPayrollPayment(payment: AccountPayment)` exportado e aceito por `PaymentRemittance.payments`.

- [x] **Step 1: Escrever os testes de falha**

Cobrir importação pública, imutabilidade, união de `PaymentRemittance`, lote
`C/30/01/040`, A-only, trailer especial, lote misto e dados de conta inválidos.

- [x] **Step 2: Executar o recorte para verificar RED**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_models.py tests/test_pagfor_itau.py -q`

Expected: FAIL porque `ItauPayrollPayment` ainda não existe.

### Task 2: Reaproveitamento do serializador salarial

**Files:**
- Modify: `src/pagfor/itau.py`
- Test: `tests/test_pagfor_itau.py`

**Interfaces:**
- Consumes: `ItauPayrollPayment` da Task 1.
- Produces: caminho de lote salarial convencional no `ItauPagForGenerator`.

- [x] **Step 1: Implementar validação e dispatch mínimos**

Extrair somente a validação comum necessária ao Cartão Salário e à folha;
selecionar forma `01` e serviço `30` para o novo wrapper, mantendo forma `60`
e bytes do Cartão Salário.

- [x] **Step 2: Executar o recorte para verificar GREEN**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_models.py tests/test_pagfor_itau.py -q`

Expected: PASS.

### Task 3: Multilote, documentação e publicação

**Files:**
- Modify: `tests/test_pagfor_cnab240_multilot.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-itau-conventional-payroll.md`

**Interfaces:**
- Consumes: lote `C/30/01/040` da Task 2.
- Produces: cobertura de multilote e documentação operacional explícita.

- [x] **Step 1: Escrever teste de preservação multilote e documentar limites**

Verificar a identidade de `generate_batches((remessa,))` e explicar A-only,
perfil ACBr, ausência de retorno/manutenção e necessidade de homologação.

- [ ] **Step 2: Rodar regressões, revisar, commitar e publicar**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suíte; revisar independentemente, integrar em
`master`, testar o `master`, fazer push e confirmar o remoto.

## Self-review

O plano não altera a semântica do fornecedor `01`: o novo wrapper é o limite
de intenção que permite serviço `30`, trailer especial e isolamento de lote.
