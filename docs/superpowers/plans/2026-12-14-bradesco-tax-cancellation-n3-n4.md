# Bradesco N3/N4 Cancellation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir exclusão Multipag Bradesco de DARF Simples N3 e GARE-SP N4.

**Architecture:** Estender o contrato já usado por `BradescoScheduleInstruction`, sem criar serializador novo. A manutenção reutiliza `_schedule_record()` para preservar o N original, trocar somente sequência, movimento e Nosso Número, e reaproveitar cabeçalhos, totais e trailers.

**Tech Stack:** Python 3.12, dataclasses, CNAB 240 e pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-bradesco-tax-cancellation-n3-n4-design.md`

## Global Constraints

- Aceitar `DarfSimplesPayment` (forma `18`) e `GareSpPayment` (formas `22`, `23`, `24`) somente em `BradescoScheduleInstruction(action="cancel")`.
- Preservar os campos fiscais de N e alterar somente sequência, `999` e Nosso Número retornado.
- Rejeitar reagendamento, FGTS O/W1, lotes mistos e instruções inválidas sem conteúdo parcial.
- Não mudar os contratos atuais de GPS/DARF, conta, boleto ou arrecadação.
- Documentar que a homologação Multipag do convênio continua necessária.

## Review Focus

- N3 e as três formas N4 precisam conservar todos os bytes fiscais; cobrir na Tarefa 1.
- `reschedule` de N3/N4 deve falhar como nos N1/N2; cobrir na Tarefa 1.
- Nosso Número de retorno precisa ser obrigatório e único no lote; cobrir na Tarefa 1.
- Misturar forma GARE-SP ou família tributária deve continuar atômico; cobrir na Tarefa 1.
- A manutenção continua com total financeiro original, não zerado; cobrir na Tarefa 1.

---

### Task 1: Estender a manutenção N3/N4

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: `BradescoScheduleInstruction(original_payment, our_number, action, new_payment_date)`.
- Produces: `BradescoPagForGenerator.generate()` com uma remessa N3 ou N4 de exclusão em `GenerationResult`.

- [x] **Step 1: escrever testes vermelhos para N3/N4**

Criar teste parametrizado para DARF Simples e GARE-SP ICMS/DR/ITCMD. Comparar a inclusão com a exclusão e exigir `999`, Nosso Número em 38–57, forma original e trailers inalterados. Criar testes de rejeição de `reschedule`, Nosso Número repetido ou vazio e lote misto.

- [x] **Step 2: executar os testes novos e confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k "schedule and (n3 or n4)" -p no:cacheprovider`

Expected: FAIL porque N3/N4 ainda são rejeitados como `original_payment`.

- [x] **Step 3: ampliar o contrato e a seleção Bradesco**

Adicionar os dois modelos ao tipo público de `BradescoScheduleInstruction`; remover apenas as rejeições N3/N4, incluí-los no conjunto permitido e aplicar o bloqueio explícito de reagendamento de tributos. Manter `_schedule_record()` e os trailers existentes.

- [x] **Step 4: executar a regressão Bradesco focada**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py tests\test_pagfor_bradesco_tax_return.py -p no:cacheprovider`

Expected: PASS.

### Task 2: Documentar e verificar

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-tax-cancellation-n3-n4.md`

**Interfaces:**
- Consumes: a exclusão N3/N4 da Tarefa 1.
- Produces: contrato público e matriz de cobertura atualizados.

- [x] **Step 1: registrar formas, limitação e homologação**

Explicar que N3 e N4 aceitam somente exclusão `999`, usam Nosso Número do retorno e conservam os dados originais da guia; manter FGTS e reagendamento fora do escopo.

- [x] **Step 2: executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

### Task 3: revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-tax-cancellation-n3-n4.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: entrega revisada e publicada em `master`.

- [x] **Step 1: solicitar revisão independente da branch**

Revisar formas, offsets N, preservação de campos fiscais, totais, regressão e limites explícitos.

- [x] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 muda apenas a autorização pública para N3/N4 e reutiliza o serializador N existente.
- Os testes cobrem todas as formas N4, bytes preservados, ação e atomicidade.
- A documentação não transforma a homologação do banco em suporte confirmado de produção.

## Execução

O usuário já determinou execução contínua, com reaproveitamento, commits e
push no repositório principal. A implementação será nativa, com revisão
independente ao final.

## Resultado da revisão

Revisão independente sem achados Critical ou Important. Ela confirmou os
offsets N, formas `18`/`22`/`23`/`24`, preservação fiscal, movimento `999`,
Nosso Número, trailers, rejeição de reagendamento e controles de GARE-SP.
O único apontamento menor — teste explícito de mistura N3/N4 — foi registrado
como cobertura diferida, pois os guardas atuais já recusam a combinação.
