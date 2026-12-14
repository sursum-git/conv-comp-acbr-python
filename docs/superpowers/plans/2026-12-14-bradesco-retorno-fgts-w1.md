# Bradesco FGTS W1 Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor o W1 de FGTS estruturado no retorno de arrecadação Multipag Bradesco sem alterar a baixa conservadora.

**Architecture:** Um leitor reutilizável em `_cnab240_fgts.py` reconhecerá somente W19 com tributo 01 e produzirá dados imutáveis. O retorno Bradesco continuará preservando todo W bruto, acrescentando a tupla tipada ao pagamento apenas para os W1 confirmados.

**Tech Stack:** Python 3, dataclasses congeladas, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-bradesco-retorno-fgts-w1-design.md`

## Global Constraints

- Aceitar somente arquivo Multipag Bradesco `089`, lote `C/22/11/012` já suportado.
- Decodificar W1 apenas com complemento `1`, uso `9` e identificador de tributo `01`.
- Preservar todo W em `raw_w_complements`; W não reconhecido nunca deve causar descarte.
- Não validar semanticamente receita, documento, identificador FGTS, lacre ou DV devolvidos.
- Um W/W1 jamais habilita `is_settled=True`; homologação real continua obrigatória.
- Acrescentar campos somente ao fim de dataclasses públicas para preservar construtores posicionais.

## Review Focus

- W19 com campos vazios ou atípicos ainda precisa ficar disponível para conferência; cobrir na Tarefa 1.
- W de subtipo/uso/tributo diferente não pode ser falsamente identificado como FGTS; cobrir na Tarefa 1.
- Dois W1 devem preservar ordem física e todos os W brutos; cobrir na Tarefa 2.
- O/Z convencional sem W deve manter a baixa existente; cobrir na Tarefa 2.
- W1 com sequência física inválida deve continuar rejeitado pelo envelope compartilhado; cobrir na Tarefa 2.

---

### Task 1: Leitor reutilizável de W1

**Files:**
- Modify: `src/pagfor/_cnab240_fgts.py`
- Test: `tests/test_pagfor_bradesco_concession_return.py`

**Interfaces:**
- Produces: `FGTSW1ReturnComplement` e
  `_read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None`.
- Consumes: registro CNAB W de 240 posições e `_occurrences` compartilhado.

- [x] **Step 1: escrever testes vermelhos de offsets W19/01**

  Construir W físico de 240 posições e afirmar sequência, receita, tipo e
  inscrição, identificador FGTS, lacre, DV e ocorrências. Cobrir campos
  vazios/atípicos e W de outro subtipo/uso/tributo que deve ficar sem objeto
  tipado.

- [x] **Step 2: executar os novos testes para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco_concession_return.py -k "fgts_w1" -p no:cacheprovider`

  Expected: FAIL porque não existe `fgts_w1_complements` nem leitor W1.

- [x] **Step 3: implementar a dataclass e o leitor W1**

  Em `_cnab240_fgts.py`, adicionar dataclass congelada e leitor privado que
  reconheça W19/01, use os slices 0-based do desenho e retorne `None` para
  qualquer W fora desse perfil, sem validar os valores devolvidos.

- [x] **Step 4: executar a regressão focada**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco_concession_return.py -k "fgts_w1" -p no:cacheprovider`

  Expected: PASS.

### Task 2: Integrar ao retorno Bradesco

**Files:**
- Modify: `src/pagfor/bradesco_concession_return.py`
- Test: `tests/test_pagfor_bradesco_concession_return.py`

**Interfaces:**
- Consumes: `_read_fgts_w1_return()` e W brutos entregues por `read_complements()`.
- Produces: `BradescoConcessionReturnPayment.fgts_w1_complements` com padrão `()`.

- [ ] **Step 1: escrever testes vermelhos de integração**

  Criar O/W1/Z e verificar a tupla tipada, a preservação simultânea de
  `raw_w_complements`, múltiplos W1, W desconhecido, baixa manual e a regressão
  O/Z convencional com baixa. Incluir W fora de sequência para verificar a
  rejeição física existente.

- [ ] **Step 2: executar os testes para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco_concession_return.py -k "fgts_w1 or ordinary_collection" -p no:cacheprovider`

  Expected: FAIL porque o pagamento não expõe W1 tipado.

- [ ] **Step 3: integrar o leitor sem alterar a baixa**

  Adicionar o campo ao fim de `BradescoConcessionReturnPayment` e derivar a
  tupla a partir dos W já agrupados. Manter `ordinary_receipt()` e todos os W
  brutos sem mudança para que qualquer W continue bloqueando baixa.

- [ ] **Step 4: executar os testes do retorno Bradesco**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 3: Documentação e verificação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: `fgts_w1_complements` da Tarefa 2.
- Produces: documentação pública do retorno W1 e registro de execução.

- [ ] **Step 1: documentar o W1 estruturado e o limite de baixa**

  Atualizar a seção Bradesco e a matriz com campos expostos, preservação do W
  bruto e ausência de baixa automática/homologação.

- [ ] **Step 2: executar regressões e suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 4: revisão, publicação e registro

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-retorno-fgts-w1.md`

**Interfaces:**
- Consumes: tarefas 1–3 concluídas.
- Produces: feature revisada, integrada e publicada em `master`.

- [ ] **Step 1: revisar a branch independentemente**

  Solicitar revisão somente leitura dos offsets W1, reconhecimento restrito,
  compatibilidade da dataclass, preservação bruta e proibição de baixa.

- [ ] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 concentra o layout W1 reutilizável e a Tarefa 2 apenas o associa
  ao retorno Bradesco.
- Todos os campos e slices vêm do manual W1 e os dados não confirmados ficam
  em bruto.
- As cinco classes de risco do Review Focus têm teste na tarefa responsável.
- A entrega não amplia baixa, manutenção ou remessa além do escopo.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa com revisão independente
ao final.
