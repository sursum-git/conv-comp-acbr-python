# CNAB 240 multilote Itaú Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor a composição multilote do SISPAG Itaú reutilizando o núcleo CNAB 240 já validado.

**Architecture:** `itau.py` valida cada remessa pela função `_build`, confere o
header comum e entrega os blocos físicos ao `_assemble_batches` compartilhado.
Uma verificação local bloqueia a mistura de lote Pix com qualquer outra forma,
como exige o manual SISPAG; nenhuma regra de lote unitário é duplicada.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240 SISPAG.

**Spec:** `docs/superpowers/specs/2026-12-16-itau-cnab240-multilot-design.md`

## Global Constraints

- Aceitar somente uma tupla não vazia de até 9.998 remessas.
- Preservar os bytes da geração unitária e a reserva do trailer de arquivo.
- Exigir contexto de arquivo idêntico e composição atômica.
- Não misturar Pix com modalidades não Pix.
- Não prometer homologação do convênio.

## Review Focus

- O segundo lote deve receber `0002` em header, detalhes e trailer, sem mudar
  seus sequenciais internos de detalhe.
- O trailer precisa contar os lotes e todas as linhas físicas após a composição.
- A segunda remessa inválida não pode retornar bytes do primeiro lote.
- Uma remessa Pix e uma não Pix devem falhar antes de montar conteúdo.
- `generate_batches((remessa,))` não pode divergir de `generate(remessa)`.

---

### Task 1: Composição multilote SISPAG

**Files:**
- Modify: `src/pagfor/itau.py`
- Modify: `tests/test_pagfor_cnab240_multilot.py`

**Interfaces:**
- Consumes: `tuple[PaymentRemittance, ...]` com contexto de arquivo comum.
- Produces: `ItauPagForGenerator.generate_batches(...) -> GenerationResult`.

- [x] **Step 1: Escrever os testes falhos de lotes Itaú**

Adicionar remessas Itaú de conta, arrecadação e Pix. Cobrir composição,
equivalência de um lote, falha atômica de lote posterior, contexto diferente e
proibição de Pix junto de outra modalidade.

- [x] **Step 2: Executar para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cnab240_multilot.py -k itau`

Expected: FAIL porque `ItauPagForGenerator` ainda não expõe `generate_batches`.

- [x] **Step 3: Implementar a montagem em `src/pagfor/itau.py`**

Adicionar `_build_batches(remittances)` e `generate_batches`. Reutilizar
`_require_batch_remittances` e `_assemble_batches`, validar os headers e
rejeitar mistura Pix/não-Pix antes da montagem.

- [x] **Step 4: Executar testes focados e regressões Itaú**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cnab240_multilot.py tests/test_pagfor_itau.py`

Expected: PASS.

- [x] **Step 5: Commit**

Registrar código e testes com `feat(pagfor): habilita multilote Itaú`.

### Task 2: Documentação pública

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-16-itau-cnab240-multilot.md`

**Interfaces:**
- Consumes: `ItauPagForGenerator.generate_batches` da Task 1.
- Produces: documentação do contexto comum, atomicidade e isolamento Pix.

- [x] **Step 1: Documentar a API multilote do Itaú**

Incluir o Itaú no resumo público, explicar até 9.998 lotes, o contexto comum,
o trailer e a separação obrigatória de Pix.

- [x] **Step 2: Executar a regressão relevante**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cnab240_multilot.py tests/test_pagfor_itau.py`

Expected: PASS.

- [x] **Step 3: Commit**

Registrar documentação e plano com `docs(pagfor): documenta multilote Itaú`.
