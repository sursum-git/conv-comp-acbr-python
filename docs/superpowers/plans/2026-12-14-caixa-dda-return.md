# Captura DDA Caixa Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** disponibilizar leitura de captura DDA Caixa `104/080`, lote `I/03/__/041`, com G, H e Y-03.

**Architecture:** criar leitor e modelos exclusivos da Caixa, reutilizando apenas os helpers CNAB 240 neutros. O perfil não compartilha o leitor financeiro Caixa porque a inscrição de lote DDA possui 15 posições e desloca os campos posteriores.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240 Caixa MO37270 v036.

**Spec:** `docs/superpowers/specs/2026-12-14-caixa-dda-return-design.md`

## Global Constraints

- API apenas de conferência, sem `production`, baixa, agendamento, deduplicação ou `is_settled`.
- Aceitar somente G, G/H, G/Y-03 e G/H/Y-03 em ordem física.
- Preservar campos brutos, sentinelas de data e segmentos físicos.
- Não inferir conciliação do total do trailer com G antes de homologação.
- Não reutilizar offsets do retorno financeiro Caixa após a inscrição do lote.
- Documentar que retorno real anonimizado do convênio é obrigatório antes de produção.

## Review Focus

- Header Caixa DDA usa inscrição de 15 posições e campos seguintes deslocados.
- G/H/Y-03 devem usar os offsets do MO37270 e rejeitar fillers/identificadores inválidos.
- Sequências, grupos, contagens e envelopes inválidos não podem ser aceitos.
- Valores em Real usam escala 2; moeda variável usa escala 5.
- A API não pode criar estado de pagamento nem aceitar `production`.

### Task 1: Contrato e testes RED

**Files:**
- Create: `tests/test_pagfor_caixa_dda_return.py`
- Modify: `src/pagfor/__init__.py`

**Interfaces:**
- Consumes: helpers neutros CNAB 240 e formatos DDA já testados.
- Produces: especificação executável do retorno Caixa DDA.

- [x] **Step 1: Criar fixtures posicionais e testes públicos falhos**

Cobrir leitura completa G/H/Y-03, quatro combinações de complementos, header deslocado, sentinelas, escala variável, títulos repetidos e ausência de estado financeiro.

- [x] **Step 2: Cobrir envelopes e estruturas inválidas**

Cobrir arquivo/lote/versão/NSA, marcador PIX, contagens, trailer, segmento órfão ou fora de ordem, Y diferente de 01/03 e fillers reservados.

- [x] **Step 3: Executar a seleção e confirmar RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa_dda_return.py -p no:cacheprovider`
Expected: FAIL porque o leitor ainda não existe.

### Task 2: Modelos, parser e exportação

**Files:**
- Create: `src/pagfor/caixa_dda_return.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_caixa_dda_return.py`

**Interfaces:**
- Consumes: contrato de testes DDA Caixa.
- Produces: `parse_caixa_dda_return(content: bytes)` e dataclasses públicas Caixa.

- [x] **Step 1: Implementar envelope e modelos Caixa DDA**

Ler arquivo/lotes e o header de 15 posições sem critérios de baixa ou de produção.

- [x] **Step 2: Implementar G, H e Y-03 com grupos físicos**

Preservar bruto, interpretar dados de forma conservadora e validar os fillers/identificadores definidos no manual.

- [x] **Step 3: Executar testes focados e regressão DDA/Caixa**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa_dda_return.py tests\test_pagfor_bradesco_dda_return.py tests\test_pagfor_santander_dda_return.py tests\test_pagfor_itau_dda_return.py tests\test_pagfor_caixa_account_return.py tests\test_pagfor_caixa_boleto_return.py tests\test_pagfor_caixa_concession_return.py tests\test_pagfor_caixa_tax_return.py -p no:cacheprovider`
Expected: PASS.

- [x] **Step 4: Commit**

Commit: `feat(pagfor): le captura DDA Caixa`.

### Task 3: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-caixa-dda-return.md`

**Interfaces:**
- Consumes: parser validado.
- Produces: limites de conferência e homologação claros ao integrador.

- [x] **Step 1: Documentar API, limites e matriz**

Explicar lote I/03/041, G/H/Y-03, header deslocado, ausência de baixa e homologação obrigatória.

- [x] **Step 2: Executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Registrar evidências e commit**

Commit: `docs: documenta captura DDA Caixa`.

### Revisão e publicação

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com RED, GREEN e suíte completa.
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- Base: `4f4af40`.
- Fonte primária: MO37270 v036, seções 3.6, header de lote, G, H e Y-03.
- ACBr: leitor base confirma G/H, mas a subclasse Caixa não implementa a captura completa nem Y-03.
- Baseline DDA/Caixa: `265 passed`.
- RED: `22 failed` porque `parse_caixa_dda_return` ainda não existe.
- GREEN focado: `36 passed`.
- Regressão DDA/Caixa: `301 passed`.
- Suíte completa: `3932 passed in 71.24s`.
- Revisão independente: nenhum achado Critical; um Important corrigido (quantidade de moeda e aviso de débito do trailer precisam ser zero) e seu teste de regressão incluído.
- Correção pós-revisão: RED `2 failed, 28 passed, 8 deselected`; GREEN focado `38 passed`; suíte completa `3934 passed in 56.75s`.
- Publicação: `master` em `31d4242`, enviado a `origin/master`; validação no repositório principal: `3934 passed in 140.95s`.
