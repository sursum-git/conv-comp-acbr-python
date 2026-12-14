# Retorno de arrecadação Banrisul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler O/W/Z BanriPag de arrecadação para conferência manual, sem baixa automática.

**Architecture:** Um parser Banrisul valida o envelope `107/C/22/11/107`, agrupa os detalhes fisicamente e expõe modelos imutáveis. Um helper interno centraliza os offsets O compartilhados, mantendo intactas as APIs de retornos existentes.

**Tech Stack:** Python 3, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-banrisul-concession-return-design.md`

## Global Constraints

- Aceitar somente arquivo e lote BanriPag `107/C/22/11/107`.
- Todo pagamento deve permanecer com `is_settled=False`.
- W é conteúdo bruto; não inferir semântica fiscal ou financeira.
- Não adicionar dependências externas nem suporte de manutenção.

## Review Focus

- Os offsets O de código, datas, valor e referências precisam conservar o conteúdo exato.
- W repetível e Z opcional devem pertencer somente ao O precedente; ordem inválida deve falhar.
- `00` em O/Z não pode produzir baixa automática.
- Arquivo `107` e lote `C/22/11/107` devem ser validados independentemente.
- A extração do decoder não pode alterar os objetos dos retornos Caixa, Sicoob, Santander e Bradesco.

---

### Task 1: Contrato e testes em vermelho

**Files:**
- Create: `tests/test_pagfor_banrisul_concession_return.py`

**Interfaces:**
- Produces: contrato de `parse_banrisul_concession_return(content: bytes)` e dos modelos de resultado.

- [x] **Step 1: Escrever fixtures 041/107 e testes de O, W, Z, ordem e não baixa**

- [x] **Step 2: Rodar o teste focado e confirmar falha pela API ausente**

Run: `python -m pytest tests/test_pagfor_banrisul_concession_return.py -q -p no:cacheprovider`
Expected: FAIL porque o parser ainda não existe.

### Task 2: Decoder comum e parser BanriPag

**Files:**
- Create: `src/pagfor/_concession_return.py`
- Modify: `src/pagfor/caixa_concession_return.py`
- Modify: `src/pagfor/sicoob_concession_return.py`
- Modify: `src/pagfor/santander_concession_return.py`
- Modify: `src/pagfor/bradesco_concession_return.py`
- Create: `src/pagfor/banrisul_concession_return.py`
- Modify: `src/pagfor/__init__.py`
- Test: `tests/test_pagfor_banrisul_concession_return.py`

**Interfaces:**
- Consumes: fixtures e contrato da Task 1.
- Produces: `parse_banrisul_concession_return(content: bytes) -> BanrisulConcessionReturn`.

- [x] **Step 1: Extrair decoder interno dos campos comuns de O**

- [x] **Step 2: Migrar os quatro leitores existentes sem mudar seus objetos públicos**

- [x] **Step 3: Implementar o parser Banrisul O/W*/Z? e exportá-lo**

- [x] **Step 4: Executar testes focados e regressões de arrecadação**

Run: `python -m pytest tests/test_pagfor_banrisul_concession_return.py tests/test_pagfor_caixa_concession_return.py tests/test_pagfor_sicoob_concession_return.py tests/test_pagfor_santander_concession_return.py tests/test_pagfor_bradesco_concession_return.py -q -p no:cacheprovider`
Expected: PASS.

### Task 3: Documentação, revisão e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: API da Task 2.
- Produces: instruções de uso que deixam explícita a conferência manual.

- [x] **Step 1: Atualizar cobertura e README**
- [x] **Step 2: Rodar suíte completa e `git diff --check`**
- [ ] **Step 3: Revisar, registrar, integrar no `master` e publicar**

## Self-Review

- As tarefas cobrem o contrato, o parser/reuso e a documentação/publicação.
- Os cinco riscos em Review Focus têm teste ou regressão associado.
- O escopo não assume semântica de W, baixa ou manutenção.
