# Bloqueio/liberação Bradesco Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** converter as instruções Bradesco `510` e `511` para bloquear ou liberar agendamentos A/J já aceitos.

**Architecture:** ampliar o contrato de `BradescoScheduleInstruction` e reutilizar `_schedule_record()` para trocar somente o movimento e o Nosso Número. O escritor, os serializadores de inclusão e os trailers existentes permanecem responsáveis pelos demais bytes.

**Tech Stack:** Python 3, pytest, CNAB 240 Multipag Bradesco.

**Spec:** `docs/superpowers/specs/2026-12-14-bradesco-schedule-block-unblock-design.md`

## Global Constraints

- `block` gera `510`; `unblock` gera `511`.
- As duas ações só aceitam `AccountPayment` e `BoletoPayment` convencional.
- `new_payment_date` deve ser `None` para bloqueio e liberação.
- Pix, N, O e FGTS mantêm as restrições existentes.
- A documentação exige homologação do convênio Bradesco.

## Review Focus

- A e J devem manter todos os bytes fora sequencial, movimento e Nosso Número.
- TED, DOC, boleto próprio e boleto de outro banco devem conservar forma, lote e trailer.
- Uma data nova em `block`/`unblock` deve falhar sem conteúdo parcial.
- Bloqueio/liberação de N/O/FGTS e Pix deve continuar rejeitada.
- `cancel` e `reschedule` existentes não podem mudar.

### Task 1: Contrato e serialização 510/511

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: `BradescoScheduleInstruction`, `_schedule_record()` e remessas A/J existentes.
- Produces: `BradescoPagForGenerator.generate()` aceita `action="block"` e `action="unblock"` para A/J convencionais.

- [x] **Step 1: Escrever testes falhos de bloqueio e liberação**

Parametrizar crédito interno, TED, DOC, boleto próprio e boleto de outro banco. Para as duas ações, comparar o registro com a inclusão e permitir alteração apenas no sequencial, bytes 15–17 e Nosso Número. Cobrir `new_payment_date` indevida e rejeição atômica para Pix, tributo N, arrecadação O e FGTS.

- [x] **Step 2: Executar os testes novos e confirmar o RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k "schedule_block or schedule_unblock" -p no:cacheprovider`
Expected: FAIL porque as ações ainda não são reconhecidas.

- [x] **Step 3: Ampliar o modelo e `_schedule_record()`**

Adicionar os dois literais de ação. Em A/J, sem data nova, gravar `510`/`511`; não alterar os caminhos existentes de cancelamento e reagendamento nem liberar modalidades excluídas.

- [x] **Step 4: Executar testes focados e regressão Bradesco**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -p no:cacheprovider`
Expected: PASS.

- [x] **Step 5: Commit**

Commit: `feat(pagfor): bloqueia agendamentos Bradesco`.

### Task 2: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-schedule-block-unblock.md`

**Interfaces:**
- Consumes: comportamento 510/511 validado na Task 1.
- Produces: uso, limites e homologação descritos ao integrador.

- [x] **Step 1: Atualizar guia e matriz Bradesco**

Documentar as ações, segmentos permitidos, ausência de data nova e as modalidades explicitamente recusadas.

- [x] **Step 2: Executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Registrar evidências e commit**

Commit: `docs: documenta bloqueio de agendamentos Bradesco`.

### Revisão e publicação

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com RED, GREEN e suíte completa.
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- Base: `a9bef71`.
- Baseline Bradesco: `286 passed` em `tests/test_pagfor_bradesco.py`.
- Manual Multipag v6: eventos A/J e G060/G061.
- ACBr: `tmAlteracao` + instruções `10`/`11` serializadas pelo escritor CNAB240.
- RED: `13 failed, 3 passed` para as ações ainda desconhecidas.
- GREEN focado: `16 passed, 286 deselected`.
- Regressão Bradesco: `302 passed`.
- Suíte completa: `3891 passed in 133.27s`.
- Revisão independente: nenhum achado Critical; um Important documental corrigido (FGTS não possui manutenção) e dois Minor também corrigidos (diagnóstico e cobertura de `unblock`).
- Correção pós-revisão: RED `1 failed, 8 passed` para o diagnóstico de ação inválida; GREEN focado `9 passed, 298 deselected`; verificação textual confirmou Pix/FGTS sem manutenção.
- Suíte completa pós-correção: `3896 passed in 117.80s`.
- Publicação: `master` em `aba8929`, enviado a `origin/master`; validação no repositório principal: `3896 passed in 179.29s`.
