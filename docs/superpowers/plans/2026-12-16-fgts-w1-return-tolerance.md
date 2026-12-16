# FGTS W1 Return Tolerance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tornar segura e reutilizável a projeção estruturada de W1/FGTS nos retornos BB, Caixa, Bradesco e Santander.

**Architecture:** Um helper interno comum converte uma sequência de W em complementos FGTS válidos, ignorando somente erro de leitura dos campos estruturados. Os leitores conservam a própria lógica de evidência bruta e baixa.

**Tech Stack:** Python 3.13, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-fgts-w1-return-tolerance-design.md`

## Global Constraints

- Capturar somente `ValueError` da projeção W1; não esconder erro estrutural de parser.
- Preservar campos brutos e ordem física dos W válidos.
- Manter `is_settled=False` na presença de qualquer W.
- Não alterar Sicoob, API pública, remessa ou homologação.

## Review Focus

- W1 inválido seguido de W1 válido deve preservar o segundo e não abortar o pagamento.
- W de subtipo desconhecido não deve entrar na projeção nem ser descartado do bruto.
- Caixa, Bradesco e Santander devem continuar bloqueando baixa com W inválido.
- O helper não pode capturar falhas de estrutura física, sequenciamento ou trailers.
- BB deve manter compatibilidade da projeção já publicada.

---

### Task 1: Helper comum e regressões de retorno

**Files:**
- Modify: `src/pagfor/_cnab240_fgts.py`
- Modify: `src/pagfor/bb_concession_return.py`
- Modify: `src/pagfor/caixa_concession_return.py`
- Modify: `src/pagfor/bradesco_concession_return.py`
- Modify: `src/pagfor/santander_concession_return.py`
- Modify: `tests/test_pagfor_bb_concession_return.py`
- Modify: `tests/test_pagfor_caixa_concession_return.py`
- Modify: `tests/test_pagfor_bradesco_concession_return.py`
- Modify: `tests/test_pagfor_santander_concession_return.py`

**Interfaces:**
- Produces: `_read_fgts_w1_complements(rows) -> tuple[FGTSW1ReturnComplement, ...]`.
- Consumes: registros W brutos de cada leitor sem alterar seu campo de auditoria.

- [x] **Step 1: Escrever testes RED de W1 inválido seguido de W1 válido**

Adicionar um caso por leitor que contenha ocorrência `"0 "` no W19/01,
evidência bruta preservada, projeção vazia para o inválido, W1 posterior
válido em ordem e ausência de baixa.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_bb_concession_return.py tests/test_pagfor_caixa_concession_return.py tests/test_pagfor_bradesco_concession_return.py tests/test_pagfor_santander_concession_return.py -v`
Expected: FAIL nos leitores ainda chamados diretamente por `_read_fgts_w1_return`.

- [x] **Step 3: Extrair e aplicar o helper**

Implementar `_read_fgts_w1_complements`; substituir as compreensões e o
helper local do BB. Capturar somente `ValueError` ao ler a projeção W1.

- [x] **Step 4: Verificar GREEN e regressões focadas**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_bb_concession_return.py tests/test_pagfor_caixa_concession_return.py tests/test_pagfor_bradesco_concession_return.py tests/test_pagfor_santander_concession_return.py -v`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add docs/superpowers/specs/2026-12-16-fgts-w1-return-tolerance-design.md docs/superpowers/plans/2026-12-16-fgts-w1-return-tolerance.md src/pagfor/_cnab240_fgts.py src/pagfor/bb_concession_return.py src/pagfor/caixa_concession_return.py src/pagfor/bradesco_concession_return.py src/pagfor/santander_concession_return.py tests/test_pagfor_bb_concession_return.py tests/test_pagfor_caixa_concession_return.py tests/test_pagfor_bradesco_concession_return.py tests/test_pagfor_santander_concession_return.py
git commit -m "fix(pagfor): tolera W1 FGTS inválido no retorno"
```

## Self-Review

- O helper e os quatro leitores cobrem os requisitos de preservação e ordem.
- Sicoob foi excluído explicitamente para não perder semântica de ocorrências.
- Cada item do Review Focus tem teste no conjunto focado.
