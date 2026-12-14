# Sicredi Current Concession Remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar inclusão Sicredi atual de arrecadação O no perfil `089/012` sem alterar o modo legado.

**Architecture:** A base de lotes 042 passará a parametrizar somente os campos que variam por perfil, mantendo seus valores atuais como padrão. Um writer privado Sicredi reutilizará o segmento O e limitará o perfil `089/012` a `ConcessionPayment` homogêneo.

**Tech Stack:** Python 3.12, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-sicredi-current-concession-remittance-design.md`

## Global Constraints

- `concession_layout="legacy_082_042"` continua padrão e compatível com a remessa atual.
- `concession_layout="current_089_012"` aceita somente `ConcessionPayment` homogêneo, com até 10.000 itens.
- O perfil atual usa arquivo `089`, lote `C/22/11/012`, indicador `01`, convênio de até quatro posições e trailer com 18 zeros.
- O perfil atual rejeita `historical_taxes=True`, convênio maior que quatro e opção inválida sem conteúdo parcial.
- O perfil atual também rejeita dados de empresa ou O que o retorno/cancelamento Sicredi não identificam; referência vazia continua válida.
- Não alterar parser O/Z, cancelamento O nem declarar homologação bancária.

## Review Focus

- O perfil padrão deve permanecer byte a byte em `082/042`, inclusive convênio de 20 posições e 24 zeros no trailer; cobrir na Tarefa 1.
- O perfil novo precisa preencher `01` em 223–224, não apenas passar no cancelador tolerante; cobrir na Tarefa 1.
- Uma remessa nova precisa ser diretamente cancelável por referência, com O `999`, NSA e trailers coerentes; cobrir na Tarefa 1.
- Lote misto ou modalidade não O não pode cair no serializador legado; cobrir na Tarefa 1.
- Limite de 10.000, convênio de cinco posições e escolha de layout inválida devem retornar diagnóstico atômico; cobrir na Tarefa 1.

---

### Task 1: Implementar o perfil atual de arrecadação

**Files:**
- Modify: `src/pagfor/_cnab240_transfer_042.py`
- Modify: `src/pagfor/sicredi.py`
- Modify: `tests/test_pagfor_sicredi.py`
- Modify: `tests/test_pagfor_sicredi_cancellation.py`

**Interfaces:**
- Consumes: `SicrediPagForGenerator.generate(remittance, *, historical_taxes=False, concession_layout="legacy_082_042")`.
- Produces: `GenerationResult` contendo O-only `748/089/C/22/11/012` quando `concession_layout="current_089_012"`.

- [x] **Step 1: escrever testes vermelhos do perfil explícito**

  Cobrir o envelope atual, posições do convênio, indicador `01`, O, trailer,
  CRLF/240, compatibilidade explícita do padrão, limite 10.000, lotes não O
  ou mistos, convênio inválido, modo histórico/opção inválida e integração de
  inclusão gerada com `generate_cancellation()`.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi.py tests\test_pagfor_sicredi_cancellation.py -k "current or layout" -p no:cacheprovider`

  Expected: FAIL porque `generate()` ainda não possui `concession_layout`.

- [x] **Step 3: parametrizar o envelope e criar o writer O atual**

  Adicionar à `_TransferBatch042` os parâmetros internos de versão de lote,
  cauda do header e reservado de trailer com defaults legados. Criar o writer
  privado Sicredi atual, com convênio de quatro posições, O homogêneo e os
  valores `089/012/01`; selecionar esse writer somente para a opção pública
  atual e devolver `Diagnostic` no campo `concession_layout` quando inválida.

- [x] **Step 4: executar a regressão Sicredi focada**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi.py tests\test_pagfor_sicredi_cancellation.py tests\test_pagfor_sicredi_concession_return.py -p no:cacheprovider`

  Expected: PASS.

- [x] **Step 5: criar o commit funcional**

  Run: `git add src/pagfor/_cnab240_transfer_042.py src/pagfor/sicredi.py tests/test_pagfor_sicredi.py tests/test_pagfor_sicredi_cancellation.py && git commit -m "feat(pagfor): adiciona arrecadacao atual sicredi"`

### Task 2: Documentar e verificar o contrato

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-current-concession-remittance.md`

**Interfaces:**
- Consumes: perfil explícito atual da Tarefa 1.
- Produces: orientação pública e matriz de cobertura atualizadas.

- [x] **Step 1: documentar a seleção de perfil e a homologação**

  Explicar a chamada `concession_layout="current_089_012"`, o escopo O-only,
  o perfil legado preservado, integração com retorno/cancelamento e a
  necessidade de convênio e arquivo real homologados.

- [x] **Step 2: executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [x] **Step 3: criar o commit de documentação**

  Run: `git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-14-sicredi-current-concession-remittance-design.md docs/superpowers/plans/2026-12-14-sicredi-current-concession-remittance.md && git commit -m "docs(pagfor): documenta arrecadacao atual sicredi"`

### Task 3: Revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-current-concession-remittance.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: entrega revisada e publicada em `master`.

- [x] **Step 1: solicitar revisão independente da branch**

  Revisar isolamento de perfil, offsets, trailer, compatibilidade legado,
  diagnósticos, limites e documentação de homologação.

- [x] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [x] **Step 3: integrar por fast-forward no master e publicar**

  Executar a suíte no `master`, fazer push e confirmar que `HEAD` e
  `origin/master` apontam ao mesmo commit.

## Self-review

- A Tarefa 1 cobre cada campo novo e conserva o envelope compartilhado como
  extensão com defaults legados.
- A integração de cancelamento prova que a saída nova respeita o leitor atual.
- Os cinco riscos de revisão possuem casos explícitos na Tarefa 1.

## Execução

O usuário já determinou execução contínua, com reaproveitamento, commits e
push no repositório principal. A implementação será nativa, com revisão
independente ao final.

## Resultado da revisão

A revisão independente encontrou dois achados Important: o perfil atual podia
emitir origem não identificável pelo retorno/cancelamento, e detalhes O com
nome ou referência inválidos podiam bloquear uma exclusão de outro item. Os
dois foram corrigidos por testes RED→GREEN; a suíte completa passou com 3.811
testes. Não houve achados Critical ou Minor.

## Publicação

Integrado por fast-forward no `master`; a suíte completa no resultado
integrado passou com 3.811 testes antes do push.
