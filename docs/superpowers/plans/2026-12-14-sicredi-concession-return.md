# Sicredi Concession Return Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler e conciliar conservadoramente o retorno Sicredi O/Z de arrecadação no perfil atual.

**Architecture:** Um adaptador próprio valida o envelope Sicredi e reaproveita o leitor comum dos campos O, a autenticação Sicredi e as verificações de código de barras. A baixa só ocorre após todos os controles físicos, financeiros e de identidade; a evidência ambígua continua acessível para conferência.

**Tech Stack:** Python 3, dataclasses congeladas, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-sicredi-concession-return-design.md`

## Global Constraints

- Aceitar somente arquivo Sicredi `748/089`, lote `C/22/11/012` e detalhes O/Z.
- Preservar campos de O, ocorrências cruas e Z mesmo quando a baixa não for permitida.
- Permitir Z ausente somente para conferência; W e detalhes fora de ordem devem ser rejeitados.
- Exigir referência empresarial identificável e Nosso Número em branco para baixa automática.
- Nunca alterar a remessa Sicredi legada `082/042`; ela permanece fora do perfil de retorno.
- Não prometer homologação sem arquivo real do convênio.

## Review Focus

- O sem Z deve permanecer acessível, mas nunca baixado; cobrir na Tarefa 1.
- Ocorrência `00` deslocada em O/Z/header/trailer não pode virar confirmação; cobrir na Tarefa 1.
- Referência vazia ou Nosso Número preenchido deve preservar o item e impedir baixa; cobrir na Tarefa 1.
- Código de barras de arrecadação inválido, especial FGTS ou valor divergente deve impedir baixa; cobrir na Tarefa 1.
- Repetições de referência, código de barras, autenticação ou protocolo devem desabilitar todos os candidatos envolvidos; cobrir na Tarefa 1.

---

### Task 1: Implementar e testar o leitor O/Z Sicredi

**Files:**
- Create: `src/pagfor/sicredi_concession_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_sicredi_concession_return.py`

**Interfaces:**
- Consumes: `_read_sicredi_return()`, `SicrediReturnAuthentication`,
  `read_concession_return_fields()` e verificadores de código de barras.
- Produces: `parse_sicredi_concession_return(content: bytes, *, production: bool = False) -> SicrediConcessionReturn` e tipos públicos de arquivo/lote/pagamento.

- [x] **Step 1: escrever testes vermelhos para O/Z atual e baixa conservadora**

  Criar fixtures de arquivo `089`, lote `C/22/11/012`, O e Z. Cobrir offsets,
  baixa em produção, leitura sem produção, ausência de Z, ocorrências e
  reservados inválidos, identificadores repetidos, totais, ligação física,
  código de barras e rejeição de `082/042`.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi_concession_return.py -p no:cacheprovider`

  Expected: FAIL porque a API ainda não existe.

- [x] **Step 3: implementar o adaptador mínimo para os testes**

  Criar as dataclasses, validar o lote e grupos O/Z, calcular o candidato de
  baixa e aplicar verificações de duplicidade sem alterar leitores existentes.
  Exportar a API em `pagfor.__init__`.

- [x] **Step 4: executar a regressão focada**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: Documentar e verificar a entrega

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-concession-return.md`

**Interfaces:**
- Consumes: API pública e critérios de baixa da Tarefa 1.
- Produces: instrução de uso e matriz de cobertura atualizadas.

- [x] **Step 1: documentar perfil, campos e limite de homologação**

  Registrar O/Z `089/012`, baixa conservadora, divergência da remessa legada
  e a necessidade de retorno real antes de produção.

- [x] **Step 2: executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 3: revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-concession-return.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: entrega revisada e publicada em `master`.

- [x] **Step 1: solicitar revisão independente da branch**

  Revisar envelope, offsets, critérios de baixa, evidências brutas e
  compatibilidade pública.

- [x] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 usa campos e controles compartilhados, sem generalização precoce.
- Os cinco riscos de entrada da seção Review Focus têm cobertura explícita.
- A documentação diferencia leitor de retorno atual da remessa histórica e não
  representa a homologação como concluída.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa, com revisão independente
ao final.
