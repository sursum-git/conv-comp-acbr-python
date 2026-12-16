# CNAB 240 Multilote Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar um arquivo CNAB 240 com múltiplos lotes Santander ou Sicoob sem alterar a geração atual de um lote.

**Architecture:** Um helper central monta o arquivo a partir de blocos físicos já validados e só troca a numeração de lote. Os adaptadores reutilizam seus builders atuais para validar cada `PaymentRemittance`, extraem seus lotes individuais e confirmam um contexto de arquivo comum antes da montagem atômica.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240 FEBRABAN.

**Spec:** `docs/superpowers/specs/2026-12-16-cnab240-multilot-design.md`

## Global Constraints

- Manter `generate(...)` compatível byte a byte.
- Aceitar somente uma tupla não vazia de no máximo 9.998 `PaymentRemittance`.
- Rejeitar contexto de arquivo divergente antes de produzir conteúdo.
- Preservar regras de homogeneidade e validação específicas de cada lote.
- Não habilitar Pix Santander ou perfis contratuais especiais nesta primeira etapa.

## Review Focus

- Um lote deve permanecer byte a byte igual à geração histórica.
- Os detalhes e trailers de cada lote precisam receber o mesmo número de lote.
- O trailer de arquivo deve contar todos os registros físicos, inclusive header e trailer.
- Uma falha no lote posterior não pode devolver conteúdo parcial.
- A reserva especial do trailer Sicoob para tributos/DARJ deve permanecer intacta.

### Task 1: Montador físico multilote

**Files:**
- Modify: `src/pagfor/_cnab240.py`
- Create: `tests/test_pagfor_cnab240_multilot.py`

**Interfaces:**
- Consumes: header de arquivo válido e blocos completos de lote (`header`, detalhes e trailer).
- Produces: `_assemble_batches(bank: str, header: str, batches: list[list[str]], file_reserved: str) -> bytes`.

- [x] **Step 1: Escrever testes falhos do núcleo**

Adicionar registros sintéticos que comprovem dois lotes, renumeração de todos
os registros de cada lote, trailer físico de arquivo e limite `9998`/`9999`.

- [x] **Step 2: Executar para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py -k assemble`
Expected: FAIL porque `_assemble_batches` não existe.

- [x] **Step 3: Implementar `_assemble_batches`**

Criar o helper em `_cnab240.py`, preservando `_assemble_batch` e
`_finish_transfer_file` como caminho de um lote. Renumerar somente índices
`3:7` e montar o trailer de arquivo a partir da contagem física.

- [x] **Step 4: Executar os testes do núcleo**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py -k assemble`
Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/_cnab240.py tests/test_pagfor_cnab240_multilot.py
git commit -m "feat(pagfor): adiciona montagem CNAB240 multilote"
```

### Task 2: API Santander multilote

**Files:**
- Modify: `src/pagfor/santander.py`
- Modify: `tests/test_pagfor_cnab240_multilot.py`

**Interfaces:**
- Consumes: `_assemble_batches` e o builder interno Santander existente.
- Produces: `SantanderPagForGenerator.generate_batches(remittances: tuple[PaymentRemittance, ...]) -> GenerationResult`.

- [x] **Step 1: Escrever testes falhos da API Santander**

Cobrir conta, boleto e GPS em lotes separados; um lote equivalente ao método
histórico; contexto divergente; e erro do segundo lote sem conteúdo parcial.

- [x] **Step 2: Executar para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py -k santander`
Expected: FAIL porque `generate_batches` não existe.

- [x] **Step 3: Implementar a API Santander**

Validar a tupla e o contexto antes da montagem. Construir todas as remessas
pelo caminho interno já validado, extrair os blocos físicos e passá-los ao
helper com a reserva de arquivo Santander.

- [x] **Step 4: Executar os testes Santander**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py -k santander tests/test_pagfor_santander.py`
Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/santander.py tests/test_pagfor_cnab240_multilot.py
git commit -m "feat(pagfor): habilita multilote Santander"
```

### Task 3: API Sicoob multilote e cobertura

**Files:**
- Modify: `src/pagfor/sicoob.py`
- Modify: `tests/test_pagfor_cnab240_multilot.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_assemble_batches` e os builders Sicoob existentes.
- Produces: `SicoobPagForGenerator.generate_batches(remittances: tuple[PaymentRemittance, ...], *, dda: bool = False, darj_profile: str | None = None) -> GenerationResult`.

- [ ] **Step 1: Escrever testes falhos da API Sicoob**

Cobrir conta + GPS em lotes separados, equivalência de um lote, reserva de
tributo/DARJ, contexto divergente e erro atômico do segundo lote.

- [ ] **Step 2: Executar para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py -k sicoob`
Expected: FAIL porque `generate_batches` não existe.

- [ ] **Step 3: Implementar a API Sicoob e documentar limites**

Reutilizar o builder de um lote, preservar a reserva escolhida pelo perfil e
documentar que cada lote permanece sujeito à homologação do convênio.

- [ ] **Step 4: Executar regressão relevante**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_cnab240_multilot.py tests/test_pagfor_santander.py tests/test_pagfor_sicoob.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/pagfor/sicoob.py tests/test_pagfor_cnab240_multilot.py README.md docs/pagfor-cobertura.md
git commit -m "feat(pagfor): habilita multilote Sicoob"
```
