# Caixa Payroll Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler o retorno de folha Caixa `104/080/C/30/01/041` dos compromissos `02` e `06` para conferência.

**Architecture:** Um parser público dedicado reutiliza os dataclasses e a leitura posicional de A/B/Z da conta Caixa, mas mantém `parse_caixa_account_return()` estritamente em `C/20`. O novo caminho nunca liquida automaticamente.

**Tech Stack:** Python 3.12, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-20-caixa-payroll-return-design.md`

## Global Constraints

- Aceitar somente `104/080/C/30/01/041` e compromisso `02` ou `06`.
- Exigir A seguido de B e permitir Z somente após B.
- Preservar os dados A/B/Z para conferência, mas manter `is_settled=False`, inclusive em produção.
- Não alterar a aceitação do parser fornecedor `parse_caixa_account_return()`.
- Executar pytest com `-p no:cacheprovider`.
- Não alegar homologação ou baixa automática.

## Review Focus

- Empresa, convênio parcial, parâmetro e conta devem coincidir entre header de arquivo e lote.
- Formas, serviço, versão, compromisso, sequenciais, trailers e total não podem ser aceitos por engano.
- B ausente/repetido e Z fora da ordem devem falhar sem retorno parcial.
- O caminho de folha não pode tornar o retorno de fornecedor permissivo nem liquidar pagamento.

---

### Task 1: Contrato posicional de retorno

**Files:**
- Create: `tests/test_pagfor_caixa_payroll_return.py`

**Interfaces:**
- Consumes: `parse_caixa_payroll_return(content, production=False)`.
- Produces: fixtures de arquivo, lote e grupos A/B/Z para folha Caixa.

- [x] **Step 1: Escrever testes de compromissos 02/06, A/B/Z e conferência manual**

  Cobrir A+B, A+B+Z, dois empregados, endereço B, controles, preservação de
  autenticação e `is_settled=False` inclusive em `production=True`.

- [x] **Step 2: Escrever testes de fronteira e separação de APIs**

  Recusar `C/20`, forma/versão/compromisso errados, identidade divergente,
  B/Z inválido, sequência/trailer/total corrompidos e `production` inválido;
  confirmar que o parser fornecedor continua recusando folha.

- [x] **Step 3: Rodar o recorte vermelho**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_caixa_payroll_return.py -q`

  Expected: falha porque o parser público ainda não existe.

### Task 2: Parser dedicado

**Files:**
- Create: `src/pagfor/caixa_payroll_return.py`
- Modify: `src/pagfor/__init__.py`
- Test: `tests/test_pagfor_caixa_payroll_return.py`

**Interfaces:**
- Produces: `parse_caixa_payroll_return(content: bytes, *, production: bool = False) -> CaixaAccountReturn`.

- [x] **Step 1: Reutilizar leitura Caixa sem abrir o perfil de fornecedor**

  Reaproveitar dataclasses e leitores posicionais de A/B/Z, com validadores
  exclusivos de arquivo e lote salarial.

- [x] **Step 2: Validar envelope, grupos e controles de folha**

  Exigir C/30/01/041, compromissos 02/06, identidade, A+B(+Z), sequenciais,
  totais e trailers; preservar dados para conferência e fixar baixa em falso.

- [x] **Step 3: Rodar testes focados e regressão Caixa**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_caixa_payroll_return.py tests/test_pagfor_caixa_account_return.py -q`

  Expected: PASS.

### Task 3: Documentação e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-caixa-payroll-return.md`

- [x] **Step 1: Documentar API, limites de baixa e homologação**

- [x] **Step 2: Revisar, executar a suíte completa e publicar no `master`**
