# Retorno Santander Multilote Misto Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor um leitor único e seguro para arquivos Santander 060 com lotes financeiros heterogêneos.

**Architecture:** O novo módulo lê uma vez o envelope Santander e despacha cada lote para os parsers privados existentes. Um helper compartilhado preserva o controle de confirmação financeiro; as regras pós-leitura de duplicidade continuam por família, sem alterar os objetos de lote já públicos.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-17-santander-mixed-return-design.md`

## Global Constraints

- Trabalhar somente na branch `codex/santander-mixed-return`.
- Escrever testes em vermelho antes do código de produção.
- Reutilizar os quatro parsers Santander; não copiar suas regras de campos ou baixa.
- DDA I/03/020 continua exclusivo de `parse_santander_dda_return`.
- Publicar no `master` somente após revisão independente e testes focados no resultado integrado.

## Review Focus

- Um lote A não pode receber confirmação financeira mais restrita que seu parser dedicado; testar em Task 1.
- Uma colisão de identificadores em lotes da mesma família deve continuar bloqueando baixa; testar em Task 1.
- DDA I/03/020 deve ser rejeitado com orientação explícita, nunca interpretado como lote financeiro; testar em Task 1.
- Um cabeçalho C de serviço ou forma não suportada deve falhar o arquivo inteiro; testar em Task 1.
- A ordem física A/J/N/O deve ser preservada, sem reordenação por tipo; testar em Task 1.

---

### Task 1: Dispatcher de retorno financeiro Santander

**Files:**
- Create: `src/pagfor/santander_return.py`
- Modify: `src/pagfor/_santander_financial_return.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_santander_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `SantanderReturn` and `parse_santander_return(content: bytes, *, production: bool = False)`.
- Consumes: private batch parsers for A, J, N and O plus their post-processing functions.

- [x] **Step 1: Write failing mixed-file tests**

Build one valid file with four sequential lots A/J/N/O using literal CNAB fixtures. Assert the exact batch types and order, parity with each dedicated parser, `production=False` manual status, rejection of an invalid later lot, and DDA I/03/020 guidance.

- [x] **Step 2: Verify RED**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_santander_return.py`

Expected: FAIL because `parse_santander_return` is not exported.

- [x] **Step 3: Implement the dispatcher and shared confirmation helper**

Extract the financial file confirmation predicate from `read_financial_return`. Dispatch each validated C lot by service/form to its existing private parser, preserve its correct confirmation flag, then replay family-specific duplicate checks without changing batch order.

- [x] **Step 4: Document the unified API and DDA boundary**

Document accepted lot families and that DDA remains a separate parser pending bank homologation.

- [x] **Step 5: Verify GREEN and mutations**

Run: `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_pagfor_santander_return.py tests/test_pagfor_santander_account_return.py tests/test_pagfor_santander_boleto_return.py tests/test_pagfor_santander_tax_return.py tests/test_pagfor_santander_concession_return.py`

Expected: PASS. Temporarily remove the DDA route guard and the family deduplication call; their covering tests must fail before restoration.

- [ ] **Step 6: Commit**

```bash
git add src/pagfor/santander_return.py src/pagfor/_santander_financial_return.py src/pagfor/__init__.py tests/test_pagfor_santander_return.py README.md docs/pagfor-cobertura.md
git commit -m "feat(pagfor): lê retorno multilote Santander"
```

## Final verification

- [x] Run the focused Santander suite and inspect the full result.
- [x] Run a bounded repository-wide pytest attempt and report it as incomplete if it exceeds 60 seconds.
- [ ] Obtain a fresh review, fix Critical/Important findings test-first, merge to `master`, push, and verify origin synchronization.
