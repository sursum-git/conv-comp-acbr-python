# Sicoob W1 Return Tolerance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preservar W inválido no retorno de arrecadação Sicoob sem perder pagamentos posteriores.

**Architecture:** Um construtor local de complemento W separa a leitura da ocorrência do restante do registro e torna a invalidade explícita. A projeção de W1/FGTS reutiliza o helper compartilhado; a baixa continua bloqueada por qualquer W.

**Tech Stack:** Python 3.13, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-sicoob-w1-return-tolerance-design.md`

## Global Constraints

- Capturar somente `ValueError` ao interpretar ocorrência de um W ou projetar W1.
- Conservar `raw_fields`, as dez posições de ocorrência e a diferença entre vazio e inválido.
- Não alterar remessa, API de geração, agrupamento físico ou regras de baixa.
- Um W, válido ou inválido, mantém `is_settled=False`.

## Review Focus

- W1 inválido seguido de outro pagamento válido deve manter os dois pagamentos e projetar apenas o W1 válido.
- W não-W1 inválido deve ficar disponível com `occurrences_valid=False`, sem ser tratado como ocorrência ausente.
- Um W com ocorrência vazia e válida continua com `occurrences_valid=True`.
- Erro de sequência ou estrutura CNAB continua levantando `ValueError`.
- Construtores posicionais existentes de `SicoobConcessionReturnComplement` devem continuar válidos.

---

### Task 1: Complementos W auditáveis no retorno Sicoob

**Files:**
- Create: `docs/superpowers/specs/2026-12-16-sicoob-w1-return-tolerance-design.md`
- Modify: `src/pagfor/sicoob_concession_return.py`
- Modify: `tests/test_pagfor_sicoob_concession_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `SicoobConcessionReturnComplement.raw_occurrences: str` e `occurrences_valid: bool` como campos keyword-only com padrões retrocompatíveis.
- Produces: `_read_tax_complement(detail: str) -> SicoobConcessionReturnComplement`.
- Consumes: `_read_fgts_w1_complements(rows)` para a projeção estruturada FGTS.

- [x] **Step 1: Escrever testes RED para W inválido**

Adicionar `test_sicoob_o_preserves_invalid_w_occurrences_without_aborting_next_payment` com `W19/01` contendo `"0 "` em 231–232, seguido de outro O/W1/Z válido. Confirmar `raw_occurrences`, `occurrences_valid=False`, W1 vazio e baixa bloqueada no primeiro; confirmar W1 estruturado no segundo. Adicionar caso de W não-W1 inválido e o caso vazio válido.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_sicoob_concession_return.py -v`
Expected: FAIL com `ValueError` da ocorrência inválida.

- [x] **Step 3: Implementar leitura auditável de W**

Em `sicoob_concession_return.py`, adicionar os campos keyword-only e `_read_tax_complement`. Converter somente o erro de `_occurrences` em marca explícita; manter a conversão de sequência fora do `try`. Trocar a projeção W1 direta por `_read_fgts_w1_complements`.

- [x] **Step 4: Documentar o contrato de conciliação**

Em `README.md` e `docs/pagfor-cobertura.md`, explicar que o complemento W expõe ocorrência bruta e validade, e que dado inválido não habilita baixa nem é descartado.

- [x] **Step 5: Verificar GREEN e regressões focadas**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_sicoob_concession_return.py tests/test_pagfor_sicoob.py -v`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-sicoob-w1-return-tolerance-design.md docs/superpowers/plans/2026-12-16-sicoob-w1-return-tolerance.md src/pagfor/sicoob_concession_return.py tests/test_pagfor_sicoob_concession_return.py
git commit -m "fix(pagfor): preserva W inválido no retorno Sicoob"
```

## Self-Review

- O único `ValueError` absorvido é o da interpretação de ocorrência W ou da projeção W1.
- Os três casos de ocorrência — válida, vazia e inválida — têm teste explícito.
- A nova informação é aditiva e keyword-only, preservando uso posicional existente.
- Toda a evidência W e a regra conservadora de baixa continuam intactas.
