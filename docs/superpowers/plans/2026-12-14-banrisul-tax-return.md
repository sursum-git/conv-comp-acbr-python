# Retorno de tributos Banrisul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Disponibilizar a leitura manual de retornos BanriPag N1/N2/N3, sem baixa automática.

**Architecture:** Um leitor Banrisul específico valida o envelope de arquivo e lote, agrupa N/W/Z fisicamente e expõe modelos imutáveis. O decoder posicional de guia federal fica em um helper interno comum, preservando as APIs Sicoob e Sicredi existentes.

**Tech Stack:** Python 3, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-banrisul-tax-return-design.md`

## Global Constraints

- Aceitar somente arquivo `107` e lote `C/22/{16,17,18}/012`.
- Manter todo pagamento com `is_settled=False`.
- Não adicionar dependências externas nem baixa automática.
- Preservar os campos brutos de guia/complementos necessários à conferência.

## Review Focus

- N1, N2 e N3 usam as posições documentadas; cada forma terá teste posicional.
- W repetível e Z opcional devem ficar associados ao N anterior e fora de ordem deve falhar.
- Ocorrência `00` não pode mudar `is_settled`; teste em arquivo estruturalmente válido.
- Cabeçalho `107` e lote `012` devem ser exigidos separadamente; testes cobrem ambos.
- A extração do decoder não pode mudar os objetos Sicoob/Sicredi; as suítes existentes serão executadas.

---

### Task 1: Fixtures e contrato público do retorno Banrisul

**Files:**
- Create: `tests/test_pagfor_banrisul_tax_return.py`
- Modify: `src/pagfor/__init__.py`

**Interfaces:**
- Produces: expectativas para `parse_banrisul_tax_return(content: bytes)` e seus modelos públicos.

- [x] **Step 1: Escrever fixtures de arquivo 041/107 e testes que importam o parser ausente**

Cobrir N1, N2, N3, W/Z, ocorrências e `is_settled is False`.

- [x] **Step 2: Executar o teste focado para confirmar falha de importação**

Run: `python -m pytest tests/test_pagfor_banrisul_tax_return.py -q -p no:cacheprovider`
Expected: FAIL porque `parse_banrisul_tax_return` ainda não existe.

### Task 2: Decoder federal reutilizável e leitor BanriPag

**Files:**
- Modify: `src/pagfor/_tax_return.py`
- Modify: `src/pagfor/sicoob_tax_return.py`
- Modify: `src/pagfor/sicredi_tax_return.py`
- Create: `src/pagfor/banrisul_tax_return.py`
- Modify: `src/pagfor/__init__.py`
- Test: `tests/test_pagfor_banrisul_tax_return.py`

**Interfaces:**
- Consumes: fixtures e contrato da Task 1.
- Produces: `parse_banrisul_tax_return(content: bytes) -> BanrisulTaxReturn` e modelos de guia, complemento, pagamento e lote.

- [x] **Step 1: Extrair `read_federal_tax_guide(row, form, factory)` em `_tax_return.py`**

Ele deve preencher receita, inscrição, código, período, valores e vencimento nas posições N1/N2/N3 já usadas pelos bancos existentes.

- [x] **Step 2: Migrar apenas os decoders Sicoob e Sicredi para o helper**

As classes públicas e seus valores precisam permanecer idênticos.

- [x] **Step 3: Implementar o parser Banrisul em `banrisul_tax_return.py`**

Reutilizar `_read_banripag_return`, `_physical_groups` com `N/W/Z` e `_read_authentication`; exigir lote tributário e forçar `is_settled=False`.

- [x] **Step 4: Exportar os tipos e a função em `pagfor.__init__`**

- [x] **Step 5: Executar os testes focados e as regressões Sicoob/Sicredi**

Run: `python -m pytest tests/test_pagfor_banrisul_tax_return.py tests/test_pagfor_sicoob_tax_return.py tests/test_pagfor_sicredi_tax_return.py -q -p no:cacheprovider`
Expected: PASS.

### Task 3: Documentação, verificação e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Test: `tests/test_pagfor_banrisul_tax_return.py`

**Interfaces:**
- Consumes: parser e modelos da Task 2.
- Produces: cobertura e limites explícitos de uso manual.

- [x] **Step 1: Documentar o parser, formas e proibição de baixa automática**

- [x] **Step 2: Rodar a suíte completa e checar whitespace**

Run: `python -m pytest -q -p no:cacheprovider` e `git diff --check`
Expected: PASS e saída limpa.

- [ ] **Step 3: Revisar, registrar, integrar no `master` e publicar**

## Self-Review

- A especificação é coberta pelas três tarefas: contrato, parser/compatibilidade e documentação/publicação.
- Os cinco riscos listados em Review Focus têm cobertura de teste ou regressão indicada.
- Os tipos produzidos e o nome da função são consistentes entre tarefas.
- O plano não amplia escopo para conciliação ou baixa financeira.
