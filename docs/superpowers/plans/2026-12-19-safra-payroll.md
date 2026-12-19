# Safra Folha CNAB 240 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar uma remessa de inclusão de folha Safra Produto 590 com A+B e encerramento oficial.

**Architecture:** Um wrapper de folha preserva `AccountPayment` e adiciona os dados exclusivos do segmento B. Um serializador Safra específico reaproveita validações CNAB comuns, mas constrói headers, detalhes, trailer e SUB conforme o Produto 590.

**Tech Stack:** Python 3, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-19-safra-payroll-design.md`

## Global Constraints

- Aceitar apenas lote `422/103/C/30/01/046` de inclusão.
- Exigir A+B para cada empregado e encerrar o arquivo em `CRLF + SUB`.
- Não implementar retorno, baixa, cancelamento, manutenção, DDA ou multilote.
- Não alegar aceite bancário antes da homologação Safra.

## Review Focus

- Os campos posicionais A e B precisam refletir conta-salário, CPF/CNPJ e endereço completo.
- O trailer deve contar registros físicos A+B e conter reservas específicas Safra.
- O caractere SUB deve ocorrer somente após o CRLF final.
- Transferências externas, campos TED/DOC e remessa misturada devem falhar sem conteúdo parcial.
- Os limites de 49.999 empregados e identificadores opcionais devem ser aplicados de forma determinística.

---

### Task 1: Contrato de folha e testes em vermelho

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_safra.py`

**Interfaces:**
- Produces: `SafraPayrollPayment` e o contrato de `SafraPagForGenerator.generate_payroll`.

- [x] **Step 1: Escrever os testes posicionais A/B, trailers, SUB e diagnósticos**
- [x] **Step 2: Rodar o teste focado e confirmar falha pela API ausente**

### Task 2: Serializador exclusivo de folha Safra

**Files:**
- Modify: `src/pagfor/safra.py`
- Test: `tests/test_pagfor_safra.py`

**Interfaces:**
- Consumes: `SafraPayrollPayment(payment, address, employee_registration, email, mobile_phone)`.
- Produces: `SafraPagForGenerator.generate_payroll(remittance) -> GenerationResult`.

- [x] **Step 1: Validar contexto, empresa, conta-salário e lote homogêneo**
- [x] **Step 2: Serializar header, lote, A/B, trailers e SUB**
- [x] **Step 3: Rodar testes focados e regressões Safra**

### Task 3: Uso, cobertura e publicação

**Files:**
- Modify: `examples/generate_pagfor_safra.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: API da Task 2.
- Produces: exemplo e limites explícitos para integração e homologação.

- [x] **Step 1: Documentar e exemplificar a folha Safra**
- [x] **Step 2: Rodar suíte completa e `git diff --check`**
- [ ] **Step 3: Revisar, registrar, integrar no `master` e publicar**

## Self-Review

- O plano separa contrato, serialização e publicação em entregas verificáveis.
- Os riscos de campos posicionais, totalização, SUB, heterogeneidade e limite
  possuem testes na Task 1/2.
- Nenhum item amplia o escopo para retorno, baixa ou homologação.
