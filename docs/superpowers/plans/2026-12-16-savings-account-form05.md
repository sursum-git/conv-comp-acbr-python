# Crédito em conta-poupança (forma 05) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Habilitar crédito interno em conta-poupança forma `05` para Bradesco, Caixa e Santander.

**Architecture:** Cada adaptador interpreta `BankAccount.account_type="03"` localmente. A forma é escolhida antes da transferência comum para não habilitar bancos sem evidência e para manter as formas existentes inalteradas.

**Tech Stack:** Python 3.13, dataclasses, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-16-savings-account-form05-design.md`

## Global Constraints

- Não criar modelo público novo nem alterar `_transfer()` compartilhado.
- `None` e `"01"` preservam a forma `01`.
- Forma `05` é interna, com câmara `000`, sem TED/DOC/finalidade/ISPB.
- Não habilitar manutenção, cancelamento, Segmento 5 ou retenção Bradesco, ou retorno.
- Lotes 01/05 devem falhar atomicamente.

## Review Focus

- Conta 03 externa, TED ou DOC não pode vazar para forma 03.
- Bradesco e Santander não podem emitir cabeçalho incorreto para lote 01/05 misto.
- Caixa precisa serializar A.18 como `2`.
- Ações de manutenção não podem aceitar forma 05 por efeito colateral.
- Conta corrente existente precisa conservar seus bytes.

---

### Task 1: Bradesco forma 05

**Files:** `src/pagfor/bradesco.py`, `tests/test_pagfor_bradesco.py`

- [x] Escrever testes vermelhos para dois créditos internos, rota inválida,
  lote misto, manutenção/Segmento 5/retenção e invariância de conta corrente.
- [x] Executar o recorte Bradesco e confirmar RED.
- [x] Implementar a classificação local de forma 05 e as rejeições.
- [x] Executar GREEN e regressão Bradesco; criar commit funcional.

### Task 2: Caixa forma 05

**Files:** `src/pagfor/caixa.py`, `tests/test_pagfor_caixa.py`

- [x] Escrever testes vermelhos para forma 05, A.18=`2`, rotas inválidas,
  lote misto, cancelamento e invariância de conta corrente.
- [x] Executar o recorte Caixa e confirmar RED.
- [x] Implementar a classificação local e rejeição de exclusão.
- [x] Executar GREEN e regressão Caixa; criar commit funcional.

### Task 3: Santander forma 05

**Files:** `src/pagfor/santander.py`, `tests/test_pagfor_santander.py`

- [x] Escrever testes vermelhos para forma 05, rotas inválidas, lote misto,
  agendamento e invariância de conta corrente.
- [x] Executar o recorte Santander e confirmar RED.
- [x] Implementar classificação local e rejeições de lote/manutenção.
- [x] Executar GREEN e regressão Santander; criar commit funcional.

### Task 4: Documentação, revisão e publicação

**Files:** `README.md`, `docs/pagfor-cobertura.md`, documentação desta tarefa

- [x] Documentar a forma 05, limites e homologação para os três bancos.
- [x] Rodar a regressão cruzada e a suíte completa.
- [ ] Solicitar revisão independente, corrigir somente achados Critical ou
  Important por TDD e repetir a suíte completa se houver correção.
- [ ] Integrar por fast-forward em `master`, testar no `master` e publicar.

## Self-review

As três tarefas funcionais são independentes por adaptador; as restrições de
rota, lote e manutenção são testadas no dono do comportamento. A tarefa final
verifica compatibilidade e não afirma homologação.

