# Caixa FGTS W1 Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor W1 de FGTS estruturado no retorno de arrecadação Caixa sem ampliar a baixa automática.

**Architecture:** O adaptador Caixa reutilizará `FGTSW1ReturnComplement` e `_read_fgts_w1_return()` já compartilhados. A nova tupla ficará após `raw_w_complements` na dataclass pública, preservando os argumentos posicionais existentes e toda a evidência bruta.

**Tech Stack:** Python 3, dataclasses congeladas, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-caixa-retorno-fgts-w1-design.md`

## Global Constraints

- Aceitar somente retorno Caixa `080`, lote `C/22/11/041` já suportado.
- Decodificar somente W19/01 com o leitor compartilhado.
- Manter todos os W em `raw_w_complements`.
- Preservar receita vazia, tipos `"1 "`/`"4 "` e CEI como devolvidos; não normalizar nem validar semanticamente.
- Um W/W1 jamais habilita `is_settled=True`; homologação real continua obrigatória.
- Acrescentar o campo novo após o último campo default da dataclass pública.

## Review Focus

- Receita Caixa de seis espaços deve chegar como string vazia; cobrir na Tarefa 1.
- Tipos `"1 "` e `"4 "`, incluindo CEI alinhado à esquerda, devem permanecer íntegros; cobrir na Tarefa 1.
- W19 com tributo diferente e W de outro subtipo devem continuar somente brutos; cobrir na Tarefa 1.
- Vários W1 preservam ordem física e todos os W brutos; cobrir na Tarefa 1.
- O/Z sem W mantém baixa e expõe a tupla vazia; cobrir pela regressão da Tarefa 1.

---

### Task 1: Integrar W1 reutilizável ao retorno Caixa

**Files:**
- Modify: `src/pagfor/caixa_concession_return.py`
- Test: `tests/test_pagfor_caixa_concession_return.py`

**Interfaces:**
- Consumes: `_read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None` e `w_complements` do grupo físico Caixa.
- Produces: `CaixaConcessionReturnPayment.fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()`.

- [x] **Step 1: escrever testes vermelhos de integração W19/01 Caixa**

  Criar W1 de 240 posições para CNPJ e CEI locais e cobrir receita vazia,
  tipos com espaço, evidência bruta, W19/02, W11, múltiplos W1, ordem e baixa
  bloqueada. Acrescentar asserção da tupla vazia ao O/Z convencional.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa_concession_return.py -k "fgts_w1 or financial_return_preserves_offsets" -p no:cacheprovider`

  Expected: FAIL porque o pagamento não expõe `fgts_w1_complements`.

- [x] **Step 3: integrar o leitor comum sem alterar a baixa**

  Importar o tipo e leitor, acrescentar a tupla após `raw_w_complements` e
  derivá-la de `w_complements`. Manter a condição `not w_complements` e todo
  o agrupamento físico inalterados.

- [x] **Step 4: executar a regressão do retorno Caixa**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: Documentar e verificar a entrega

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-caixa-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: `CaixaConcessionReturnPayment.fgts_w1_complements` da Tarefa 1.
- Produces: documentação pública e registro de execução da entrega.

- [x] **Step 1: documentar dados estruturados e limite de baixa**

  Atualizar a seção Caixa no README e na cobertura com os campos W1,
  preservação do bruto e exigência de conferência/homologação.

- [x] **Step 2: executar regressão e suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 3: revisão, publicação e registro

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-caixa-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: feature revisada, integrada e publicada em `master`.

- [x] **Step 1: revisar a branch independentemente**

  Solicitar revisão somente leitura de compatibilidade, valores Caixa,
  reconhecimento restrito, preservação bruta e proibição de baixa.

- [ ] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 adapta somente o retorno Caixa e não toca no escritor W1 local.
- A estrutura compartilhada cobre os offsets, enquanto os testes tratam os
  valores específicos da Caixa como evidência não normalizada.
- Todos os riscos da seção Review Focus têm teste ou regressão explícita.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa com revisão independente
ao final.
