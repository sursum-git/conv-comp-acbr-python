# Sicoob FGTS W1 Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor o W1 de FGTS estruturado no retorno de arrecadação Sicoob sem alterar a baixa conservadora.

**Architecture:** O retorno Sicoob reutilizará `FGTSW1ReturnComplement` e `_read_fgts_w1_return()` já compartilhados. Ele manterá a tupla legada `tax_complements` e acrescentará a tupla tipada apenas para W19/01 confirmado.

**Tech Stack:** Python 3, dataclasses congeladas, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-sicoob-retorno-fgts-w1-design.md`

## Global Constraints

- Aceitar somente o retorno Sicoob `087`, lote `C/22/11/012` já suportado.
- Reutilizar o leitor que reconhece exclusivamente W19/01.
- Manter `tax_complements` e todo W desconhecido em bruto.
- Não validar semanticamente os dados devolvidos pelo banco.
- Um W/W1 jamais habilita `is_settled=True`; homologação real continua obrigatória.
- Acrescentar o campo novo ao fim da dataclass pública para preservar construtores posicionais.

## Review Focus

- W19 com campos vazios ou atípicos deve continuar estruturado para conferência; cobrir na Tarefa 1.
- W de subtipo, uso ou tributo diferente não pode ser identificado como FGTS; cobrir na Tarefa 1.
- Dois W1 devem preservar ordem física e todos os W brutos; cobrir na Tarefa 1.
- O/Z convencional sem W deve manter a baixa existente; já coberto pela regressão da Tarefa 1.
- W fora da sequência física deve continuar rejeitado pelo envelope compartilhado; já coberto pela regressão da Tarefa 1.

---

### Task 1: Integrar W1 reutilizável ao retorno Sicoob

**Files:**
- Modify: `src/pagfor/sicoob_concession_return.py`
- Test: `tests/test_pagfor_sicoob_concession_return.py`

**Interfaces:**
- Consumes: `_read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None` e grupos físicos W já lidos pelo retorno Sicoob.
- Produces: `SicoobConcessionReturnPayment.fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()`.

- [x] **Step 1: escrever testes vermelhos de integração W19/01**

  Criar helpers de W1 CNAB de 240 posições e cobrir campos completos,
  preservação concomitante de `tax_complements`, W desconhecido, dois W1 em
  ordem física, campos de negócio atípicos e bloqueio de baixa.

- [x] **Step 2: executar os novos testes para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob_concession_return.py -k "fgts_w1" -p no:cacheprovider`

  Expected: FAIL porque o pagamento não expõe `fgts_w1_complements`.

- [x] **Step 3: integrar o leitor comum sem alterar a baixa**

  Importar o tipo e o leitor, acrescentar o campo ao fim da dataclass e
  construir a tupla a partir dos W de `complements`. Manter a construção de
  `tax_complements` e a condição `not tax` inalteradas.

- [x] **Step 4: executar a regressão do retorno Sicoob**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: Documentar e verificar a entrega

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-sicoob-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: `SicoobConcessionReturnPayment.fgts_w1_complements` da Tarefa 1.
- Produces: documentação pública e registro de execução da entrega.

- [x] **Step 1: documentar dados estruturados e limite de baixa**

  Atualizar a seção Sicoob do README e da cobertura, expondo os campos W1,
  preservação de `tax_complements` e necessidade de conferência/homologação.

- [x] **Step 2: executar regressão e suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 3: revisão, publicação e registro

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-sicoob-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: feature revisada, integrada e publicada em `master`.

- [ ] **Step 1: revisar a branch independentemente**

  Solicitar revisão somente leitura da compatibilidade da dataclass,
  reconhecimento restrito, preservação bruta e proibição de baixa.

- [ ] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 modifica somente o adaptador Sicoob e usa o leitor já testado.
- Os cinco riscos da seção Review Focus são verificados pela Tarefa 1 e pela
  regressão existente do parser físico.
- O plano não amplia a semântica de W, a remessa ou a baixa automática.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa com revisão independente
ao final.
