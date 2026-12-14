# Santander FGTS W1 Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor W1 de FGTS estruturado no retorno de arrecadação Santander, sem ampliar a baixa automática.

**Architecture:** O adaptador Santander reutilizará `FGTSW1ReturnComplement` e `_read_fgts_w1_return()` já compartilhados. A tupla pública nova será acrescentada ao fim do pagamento, mantendo `raw_w_complements` e a regra atual de baixa.

**Tech Stack:** Python 3, dataclasses congeladas, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-santander-retorno-fgts-w1-design.md`

## Global Constraints

- Aceitar somente retorno Santander `060`, lote `C/22/11` nas versões `010` e `030` já suportadas.
- Decodificar somente W19/01 com o leitor compartilhado.
- Preservar todo W em `raw_w_complements`.
- Aceitar os dados específicos Santander retornados (`000000`, `02` e `04`) sem validação semântica.
- Um W/W1 jamais habilita `is_settled=True`; homologação real continua obrigatória.
- Acrescentar o campo novo no fim da dataclass pública para preservar construtores posicionais.

## Review Focus

- W19 com receita `000000`, CNPJ `02` ou CEI `04` precisa permanecer estruturado; cobrir na Tarefa 1.
- W de subtipo, uso ou tributo diferente não pode receber semântica FGTS; cobrir na Tarefa 1, complementado pelo leitor compartilhado.
- Dois W1 devem preservar ordem física e todo W bruto; cobrir na Tarefa 1.
- O/Z convencional sem W deve manter baixa na versão `030`; cobrir pela regressão da Tarefa 1.
- Versão `010`, W fora de ordem e retorno sem Z continuam nas regras existentes; cobrir pela regressão da Tarefa 1.

---

### Task 1: Integrar W1 reutilizável ao retorno Santander

**Files:**
- Modify: `src/pagfor/santander_concession_return.py`
- Test: `tests/test_pagfor_santander_concession_return.py`

**Interfaces:**
- Consumes: `_read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None` e W agrupados em `supplements`.
- Produces: `SantanderConcessionReturnPayment.fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()`.

- [x] **Step 1: escrever testes vermelhos de integração W19/01**

  Criar W1 de 240 posições e cobrir CNPJ/receita Santander, CEI, preservação
  conjunta de `raw_w_complements`, W desconhecido, múltiplos W1 em ordem e
  bloqueio de baixa.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander_concession_return.py -k "fgts_w1" -p no:cacheprovider`

  Expected: FAIL porque o pagamento não expõe `fgts_w1_complements`.

- [x] **Step 3: integrar o leitor comum sem alterar a baixa**

  Importar o tipo e o leitor, acrescentar o campo ao fim da dataclass e
  derivar a tupla de `supplements`. Manter `raw_w_complements` e a condição
  `not supplements` sem mudanças.

- [x] **Step 4: executar a regressão do retorno Santander**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: Documentar e verificar a entrega

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-santander-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: `SantanderConcessionReturnPayment.fgts_w1_complements` da Tarefa 1.
- Produces: documentação pública e registro de execução da entrega.

- [ ] **Step 1: documentar dados estruturados e limite de baixa**

  Atualizar as seções Santander com os campos W1, preservação do bruto e
  exigência de conferência/homologação.

- [ ] **Step 2: executar regressão e suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 3: revisão, publicação e registro

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-santander-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: feature revisada, integrada e publicada em `master`.

- [ ] **Step 1: revisar a branch independentemente**

  Solicitar revisão somente leitura da compatibilidade, reconhecimento
  restrito, preservação bruta e proibição de baixa.

- [ ] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 só integra ao adaptador Santander a estrutura compartilhada já
  testada.
- O plano cobre os valores específicos da remessa Santander sem inventar
  validação sem amostra homologada.
- Os cinco riscos do Review Focus recebem teste direto ou regressão física
  existente.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa com revisão independente
ao final.
