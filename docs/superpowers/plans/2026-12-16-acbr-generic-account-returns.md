# ACBr Generic Account Returns Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler o retorno A/B/C/D/5/Z base do ACBr para CECRED, Cresol e Safra, exclusivamente para conferência.

**Architecture:** Uma engine parametrizada valida envelopes imutáveis e cria dataclasses comuns. A abre cada grupo; complementos seguem associados pela ordem física, com B/C/Z normalizados apenas nos campos que o leitor Delphi já interpreta. D, 5 e B Pix são preservados em bruto.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-generic-account-returns-design.md`

## Global Constraints

- Aceitar somente `085/088/C/20/<01|03|41>/045`, `133/087/C/20/<01|03|41>/045` e `422/103/C/20/<01|03>/000`.
- Aceitar somente retorno tipo `2`, linhas de 240 posições e Ctrl-Z no final do arquivo.
- Preservar todos os complementos físicos; interpretar somente A, B convencional, C e Z.
- Fixar `is_settled=False`; não oferecer `production`, baixa, manutenção, Pix nem homologação.
- Não incluir HSBC ou Unicred nesta engine.

## Review Focus

- B com iniciação Pix não pode ser interpretado como B convencional; o teste mantém apenas o complemento bruto.
- D e 5 podem ocorrer depois de A, mas não podem receber semântica que o leitor-base não tem.
- B/C/D/5/Z repetidos e em ordem física não canônica devem permanecer associados ao A anterior.
- CECRED/Cresol não podem aceitar forma 02; Safra não pode aceitar a forma 41.
- Ocorrência `00`, Z e Ctrl-Z não podem alterar `is_settled`.

---

### Task 1: Engine compartilhada, wrappers e cobertura posicional

**Files:**
- Create: `src/pagfor/_acbr_account_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_acbr_account_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `AccountReturnBatch`, `_read_rows`, `_read_lots`, `_occurrences`, `_read_amount`, `_read_date` e `_read_decimal`.
- Produces: `AcbrAccountReturn`, `AcbrAccountReturnBatch`, `AcbrAccountReturnPayment`, `AcbrAccountReturnBeneficiary`, `AcbrAccountReturnRetention`, `AcbrAccountReturnAuthentication`, `AcbrAccountReturnComplement`.
- Produces: `parse_cecred_account_return`, `parse_cresol_account_return`, `parse_safra_account_return`.

- [x] **Step 1: Escrever testes RED dos perfis e grupos físicos**

Criar fixtures CNAB-240 para os três envelopes. Cobrir A/B/C/Z normalizados, B Pix bruto, D/5 e Z repetidos, associação entre dois As, Ctrl-Z, ausência de baixa, formas estritas e envelopes/ordens/contagens inválidos.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_account_return.py -v -p no:cacheprovider`
Expected: FAIL porque as APIs ainda não existem.

- [x] **Step 3: Implementar engine e funções públicas**

Criar dataclasses, perfis, agrupamento físico permissivo depois de A e parser de envelope. Converter A, B convencional, C e Z; preservar todos os complementos e fixar `is_settled=False`.

- [x] **Step 4: Atualizar exports e documentação**

Exportar os tipos e wrappers. Documentar os três perfis de conferência, as exclusões, D/5/B Pix em bruto e a ausência de homologação/baixa.

- [x] **Step 5: Executar GREEN e regressão relacionada**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_account_return.py tests/test_pagfor_cecred.py tests/test_pagfor_cresol.py tests/test_pagfor_safra.py -v -p no:cacheprovider`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-acbr-generic-account-returns-design.md docs/superpowers/plans/2026-12-16-acbr-generic-account-returns.md src/pagfor/_acbr_account_return.py src/pagfor/__init__.py tests/test_pagfor_acbr_account_return.py
git commit -m "feat(pagfor): lê retornos de conta base ACBr"
```

## Self-Review

- Os perfis são estritos e não afirmam retorno homologado.
- O resultado não oferece produção, baixa ou manutenção.
- B Pix, D/5, complementos repetidos, grupos físicos inválidos e formas cruzadas possuem testes posicionais.
- Três APIs usam a mesma engine, sem cópia do parser.
