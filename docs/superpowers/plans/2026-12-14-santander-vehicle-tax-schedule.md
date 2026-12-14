# Manutenção de tributos veiculares Santander Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** gerar comandos Santander de bloqueio e desbloqueio para IPVA, DPVAT e licenciamento já agendados.

**Architecture:** os três produtos continuam usando seus serializadores N atuais. A manutenção apenas amplia o tipo da instrução e aplica o mutador comum que troca `510`/`511` e o Nosso Número, preservando campos fiscais, lote e total.

**Tech Stack:** Python 3, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-santander-vehicle-tax-schedule-design.md`

## Global Constraints

- Não alterar o leiaute de inclusão, nem adicionar baixa, envio ou retorno.
- Aceitar exclusivamente `block` e `unblock`, com Nosso Número válido e único.
- Gerar `C/22/25|27|26/010` e preservar o valor financeiro original.
- Documentar homologação obrigatória do convênio Santander.

## Review Focus

- Cada forma veicular precisa manter sua própria forma e versão de lote.
- Só as posições 15–17 e 38–57 do N podem diferir da inclusão equivalente.
- Um lote de manutenção não pode misturar formas ou inclusões.
- Nosso Número repetido ou inválido deve continuar rejeitado antes de serializar.
- Os trailers devem totalizar os valores originais, não zero.

### Task 1: Contrato e serialização da manutenção veicular

**Files:**
- Modify: `tests/test_pagfor_santander.py`
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/santander.py`

**Interfaces:**
- Consumes: `SantanderTaxScheduleInstruction`, `_schedule_tax()` e os serializadores N3/N4/N5 existentes.
- Produces: `SantanderPagForGenerator.generate()` aceita instruções dos três modelos veiculares.

- [x] **Step 1: Escrever testes falhos para IPVA, DPVAT e licenciamento**

Criar teste parametrizado para `block` e `unblock` que compare a manutenção
com a inclusão e confirme `510`/`511`, Nosso Número, forma, versão e total.
Trocar as expectativas antigas que rejeitam manutenção veicular por testes de
mistura entre formas, inclusões e identificadores repetidos.

- [x] **Step 2: Executar os testes novos e confirmar o RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander.py -k "vehicle and schedule" -p no:cacheprovider`
Expected: FAIL porque os veículos são recusados como `original_payment`.

- [x] **Step 3: Ampliar a instrução e aplicar o mutador N**

Atualizar a união de tipos e a mensagem de validação para as três guias.
Nos três ramos de veículos em `_build()`, chamar `_schedule_tax()` após o
segmento N ter sido serializado.

- [x] **Step 4: Executar testes focados e regressão Santander**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander.py -p no:cacheprovider`
Expected: PASS.

- [x] **Step 5: Commit**

Commit: `feat(pagfor): adiciona manutencao veicular Santander`

### Task 2: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-santander-vehicle-tax-schedule.md`

**Interfaces:**
- Consumes: comportamento validado na Task 1.
- Produces: limites de uso e exigência de homologação documentados.

- [x] **Step 1: Documentar as formas e limites**

Adicionar a manutenção veicular ao trecho Santander do README e da matriz de
cobertura, incluindo `510/511`, formas 25/27/26, Nosso Número retornado e
homologação do convênio.

- [x] **Step 2: Executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Registrar evidências e commit**

Marcar tarefas concluídas, registrar RED/GREEN e commit:
`docs: documenta manutencao veicular Santander`.

### Revisão e publicação

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com RED, GREEN e suíte completa (nenhum achado).
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- Base: `3865 passed` com `pytest -q -p no:cacheprovider`.
- Manual: Santander YLEC_2403 v11.7, segmento N, G011/G012/G017 e trailer N.
- RED: `8 failed` nos contratos veiculares por `original_payment` rejeitado.
- GREEN focado: `8 passed, 214 deselected` em `-k "vehicle and schedule"`.
- Regressão Santander: `222 passed` em `tests/test_pagfor_santander.py`.
- Suíte completa: `3872 passed` com `pytest -q -p no:cacheprovider`.
- Revisão independente: nenhum achado Critical, Important ou Minor.
- Integração: fast-forward em `master` de `a7a5745` para `5cd0c99`.
- Validação em `master`: `3872 passed` com `pytest -q -p no:cacheprovider`.
- Publicação: `a7a5745` → `5cd0c99` em `origin/master`.
