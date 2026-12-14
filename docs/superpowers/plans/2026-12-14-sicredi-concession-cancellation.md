# Sicredi Concession Cancellation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cancelar agendamentos Sicredi de arrecadação O no perfil atual sem criar conversão do leiaute legado.

**Architecture:** O cancelador reutilizará a API, a validação de arquivo, a seleção, o NSA e os trailers existentes. Um caminho específico valida O isolado no lote `C/22/11/012` e reemite somente as linhas O selecionadas com movimento `999`.

**Tech Stack:** Python 3, dataclasses existentes, pytest e CNAB 240 de 240 posições.

**Spec:** `docs/superpowers/specs/2026-12-14-sicredi-concession-cancellation-design.md`

## Global Constraints

- Aceitar somente inclusão Sicredi `748/089/C/22/11/012` de um lote O-only.
- Não aceitar nem converter o perfil legado `082/042` gerado localmente.
- Usar referência empresarial não vazia, única e alinhada como chave de cada O selecionado; O não selecionado pode manter a referência opcional do guia.
- Reemitir somente O, mudando `000` para `999`, com NSA sucessor e trailers recalculados.
- Rejeitar W, Z, FGTS/complementos, Nosso Número/reservado preenchido e originais com ocorrência.
- Preservar os caminhos A/B e J/J52 e não prometer homologação sem arquivo real.

## Review Focus

- Um único O válido deve formar arquivo mínimo de cinco registros; cobrir na Tarefa 1.
- O selecionado deve manter a ordem física, não a ordem de `payer_references`; cobrir na Tarefa 1.
- O selecionado sem referência, com referência selecionada repetida ou com Nosso Número preenchido não pode gerar conteúdo; cobrir na Tarefa 1.
- W/Z ou sequência física inválida precisam ser rejeitados, não descartados; cobrir na Tarefa 1.
- Contagem/total/NSA de entrada e saída devem permanecer coerentes com detalhe único; cobrir na Tarefa 1.

---

### Task 1: Testar e implementar cancelamento O atual

**Files:**
- Modify: `src/pagfor/_sicredi_cancellation.py`
- Modify: `src/pagfor/sicredi.py`
- Modify: `tests/test_pagfor_sicredi_cancellation.py`

**Interfaces:**
- Consumes: `SicrediPagForGenerator.generate_cancellation(original_content, payer_references, last_file_sequence, generated_at)`.
- Produces: `GenerationResult` com conteúdo de cancelamento O-only `089/012` ou diagnósticos sem conteúdo.

- [x] **Step 1: escrever testes vermelhos do O-only atual**

  Criar inclusão manual `089/C/22/11/012` com múltiplos O e cobrir saída na
  ordem física, `999`, NSA, contagens, totais, seleção, perfil legado,
  referência/Nosso Número/reservado, complemento e controles inválidos.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi_cancellation.py -k "concession" -p no:cacheprovider`

  Expected: FAIL porque o cancelador atual rejeita `C/22/11/012`.

- [x] **Step 3: implementar o caminho O sem alterar A/B ou J/J52**

  Validar o envelope O, grupos de um detalhe, campos e total original;
  selecionar referências, resequenciar O, trocar somente o movimento e
  reutilizar NSA/trailers existentes. Atualizar a docstring pública.

- [x] **Step 4: executar a regressão Sicredi focada**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicredi.py tests\test_pagfor_sicredi_cancellation.py tests\test_pagfor_sicredi_concession_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: Documentar e verificar

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-concession-cancellation.md`

**Interfaces:**
- Consumes: cancelamento O atual da Tarefa 1.
- Produces: contrato público e matriz de cobertura atualizados.

- [x] **Step 1: documentar entrada atual, limite legado e retorno BF**

  Explicar que a API recebe inclusão 089/012 aceita pelo convênio e que a
  remessa local 082/042 não é convertida; registrar a confirmação BF e a
  homologação pendentes.

- [x] **Step 2: executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 3: revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-sicredi-concession-cancellation.md`

**Interfaces:**
- Consumes: tarefas 1–2 concluídas.
- Produces: entrega revisada e publicada em `master`.

- [x] **Step 1: solicitar revisão independente da branch**

  Revisar envelope, O-only, seleção, controles, compatibilidade A/B/J/J52 e
  documentação do perfil legado.

- [x] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [ ] **Step 3: criar commits, integrar por fast-forward no master e publicar**

  Executar os testes no `master`, fazer push e confirmar `HEAD == origin/master`.

## Self-review

- A Tarefa 1 acrescenta somente a variante O no mecanismo existente.
- Os riscos de O-only, seleção, controles e compatibilidade têm teste explícito.
- O plano separa entrada atual homologável da geração legada e não promete BF.

## Execução

O usuário determinou execução contínua, com reaproveitamento, commits e push
no repositório principal. A implementação será nativa, com revisão independente
ao final.

## Resultado da revisão

Revisão independente concluída sem achados Critical, Important ou Minor. Foram
verificados os offsets do O, o perfil `089/C/22/11/012`, limite, NSA, trailers,
seleção de referência opcional, rejeição de W/Z e compatibilidade A/B/J/J52.
