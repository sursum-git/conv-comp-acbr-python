# Santander Payroll Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler retorno Santander de folha `033/060/C/30/01|05/031` somente para conferência.

**Architecture:** Criar um parser de folha dedicado que reutiliza os dataclasses
e campos A/B de retorno Santander, sem ampliar a semântica da rota de
fornecedores. O dispatcher financeiro reconhece C/30 e preserva o lote na
ordem física.

**Tech Stack:** Python, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-20-santander-payroll-return-design.md`

## Global Constraints

- Expor `parse_santander_payroll_return(content, production=False)`.
- Aceitar somente `033/060/C/30/01|05/031`, A+B obrigatório por empregado.
- Reutilizar `SantanderAccountReturn*`; manter `is_settled=False`.
- Preservar a rota de fornecedores `parse_santander_account_return`.
- Não inferir baixa, aceite bancário, Z/C ou B opcional.
- Executar pytest com `-p no:cacheprovider`.

## Review Focus

- O header de folha não pode ser validado como header de fornecedor.
- C/30 não pode ser aceito pelo parser de C/20/C/23 por acidente.
- B deve ser obrigatório e único após cada A.
- `production=True` nunca pode elevar folha a `is_settled=True`.
- O dispatcher unificado não pode reordenar ou omitir o lote C/30.

---

### Task 1: Contrato vermelho de retorno

**Files:**

- Create: `tests/test_pagfor_santander_payroll_return.py`
- Modify: `tests/test_pagfor_santander_return.py`

- [x] **Step 1: Escrever fixtures e testes posicionais de C/30**

Cobrir formas 01/05, A+B, CPF/documento, datas, valores, total e
`is_settled=False` inclusive em produção.

- [x] **Step 2: Escrever testes de isolamento e estrutura inválida**

Cobrir B ausente/repetido, C/Z, forma/versão inválida, identidade divergente,
sequência e preservação da rejeição pelo parser de fornecedores.

- [x] **Step 3: Rodar o recorte vermelho**

Run: `python -m pytest -p no:cacheprovider tests\test_pagfor_santander_payroll_return.py tests\test_pagfor_santander_return.py -q`

Expected: FAIL porque o parser de folha e o despacho C/30 ainda não existem.

### Task 2: Parser dedicado e despacho financeiro

**Files:**

- Create: `src/pagfor/santander_payroll_return.py`
- Modify: `src/pagfor/santander_return.py`
- Modify: `src/pagfor/__init__.py`

- [x] **Step 1: Implementar parser C/30 de conferência**

Reutilizar as estruturas e leitura A/B Santander, validar envelope/controles e
manter todos os pagamentos sem baixa automática.

- [x] **Step 2: Integrar exportação e dispatcher multilote**

Fazer o parser unificado reconhecer C/30 sem mudar C/20/C/23.

- [x] **Step 3: Rodar o recorte verde**

Run: `python -m pytest -p no:cacheprovider tests\test_pagfor_santander_payroll_return.py tests\test_pagfor_santander_account_return.py tests\test_pagfor_santander_return.py -q`

Expected: PASS.

### Task 3: Documentação, revisão e publicação

**Files:**

- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-santander-payroll-return.md`

- [x] **Step 1: Documentar retorno somente para conferência**

Explicar API, envelope, A+B obrigatório, ausência de baixa/cancelamento e
homologação necessária.

- [x] **Step 2: Rodar regressão e revisão independente**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suíte.

- [x] **Step 3: Integrar e publicar**

Integrar em `master`, repetir o recorte Santander, fazer push e confirmar o
remoto.
