# Transferências Itaú de Poupança e Mesma Titularidade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar formas Itaú SISPAG `05`, `06` e `43` por `AccountPayment` com validação explícita e sem regressão nas formas existentes.

**Architecture:** `src/pagfor/itau.py` continuará sendo o único ponto de seleção de forma. Uma pequena validação local do `BankAccount` distinguirá conta corrente de poupança antes de classificar o destino e a titularidade normalizada; A/B, C de faturas, lote e trailers existentes serão reutilizados.

**Tech Stack:** Python, dataclasses, pytest, CNAB 240 SISPAG.

**Spec:** `docs/superpowers/specs/2026-12-20-itau-same-holder-transfers-design.md`

## Global Constraints

- Não criar modelo público novo nem mudar o formato de `AccountPayment`.
- Preservar `01`, `03` e `41` byte a byte para entradas já válidas.
- Usar `account_type="03"` somente para poupança interna `05`; `None` e `"01"` são conta corrente.
- Selecionar `06`/`43` somente por CPF/CNPJ CNAB normalizado igual ao da empresa.
- Não habilitar `07`, folha, OP ou conta-investimento.
- Nenhuma afirmação de homologação bancária.

## Review Focus

- Poupança externa, TED/DOC e câmara diferente de `000` não podem vazar para uma forma suportada.
- DOC de mesma titularidade deve falhar, nunca produzir forma `03`.
- `account_type="02"`, `payment_account_number` e ISPB não podem ser silenciosamente ignorados.
- O invólucro de faturas deve manter A/B/C e o total financeiro em `06`/`43`; deve rejeitar poupança `05`.
- `517`, `519` e `999` precisam usar o layout A já validado para as três novas formas.
- Lotes com formas diferentes devem permanecer atômicos e contas correntes anteriores devem manter os bytes.

---

### Task 1: Contrato vermelho das formas de conta Itaú

**Files:**
- Modify: `tests/test_pagfor_itau.py`

**Interfaces:**
- Consumes: `AccountPayment`, `BankAccount`, `ItauInvoicePayment` e `ItauPagForGenerator` públicos.
- Produces: testes posicionais para `05`, `06`, `43`, erros de rota e compatibilidade de faturas.

- [x] **Step 1: Escrever os testes de falha**

Adicionar fixtures/parametrizações que esperam cabeçalho `20<forma>040`, A/B
convencionais e, para fatura, C após A/B em `06`/`43` e rejeição em `05`;
adicionar a rejeição de DOC da própria empresa e de campos sem contrato.

- [x] **Step 2: Executar o recorte para verificar RED**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau.py -q`

Expected: FAIL porque `05`/`06` ainda são classificados como `01` e `43`
como `41`, enquanto mesma titularidade é rejeitada.

### Task 2: Classificação local e validação

**Files:**
- Modify: `src/pagfor/itau.py`
- Test: `tests/test_pagfor_itau.py`

**Interfaces:**
- Consumes: formas esperadas na Task 1.
- Produces: `_transfer_fields(payment, destination, same_holder, account_type)` com forma, finalidade DOC e finalidade TED para A.

- [x] **Step 1: Implementar a seleção mínima**

Validar os dados convencionais não suportados, selecionar `05` antes da
titularidade e derivar `same_holder` por `_registration` normalizado. Para
conta corrente, escolher `06` interno e `43` para TED externa; preservar as
regras de fornecedor `01`/`03`/`41`.

- [x] **Step 2: Executar o recorte para verificar GREEN**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau.py -q`

Expected: PASS.

### Task 3: Manutenção dos pagamentos novos

**Files:**
- Modify: `src/pagfor/_itau_manutencao.py`
- Modify: `tests/test_pagfor_itau_schedule.py`

**Interfaces:**
- Consumes: `ItauScheduleInstruction(payment_form, our_number, action, ...)` público.
- Produces: manutenção A `517`/`519`/`999` para `05`, `06` e `43`.

- [x] **Step 1: Escrever testes de falha para as três formas**

Estender a parametrização posicional existente para confirmar cabeçalho,
segmento A, data/valor e Nosso Número de cada ação nas novas formas.

- [x] **Step 2: Executar o recorte para verificar RED**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_schedule.py -q`

Expected: FAIL porque as formas não constam de `_LAYOUTS`.

- [x] **Step 3: Mapear as três formas para `_ACCOUNT`**

Adicionar `05`, `06` e `43` ao mesmo conjunto que `01`, `03`, `41` e `45`;
não duplicar o serializador A.

- [x] **Step 4: Executar o recorte para verificar GREEN**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_itau_schedule.py -q`

Expected: PASS.

### Task 4: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-itau-same-holder-transfers.md`

**Interfaces:**
- Consumes: formas emitidas pela Task 2.
- Produces: instrução de uso, limites contratuais e cobertura atualizada.

- [x] **Step 1: Documentar formas, campos e homologação**

Atualizar a tabela Itaú para `05`, `06` e `43`, informar a regra de
titularidade e os itens que seguem fora do escopo.

- [x] **Step 2: Rodar regressões**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suíte.

- [x] **Step 3: Revisar, commitar e publicar**

Fazer revisão independente; corrigir achados relevantes por TDD; integrar em
`master`, executar teste no `master`, fazer push e confirmar o remoto.

Concluído em `a1cf33a`: duas revisões independentes, correção conservadora do
Segmento C em `05`, 302 testes direcionados, 5.313 testes completos e recorte
Itaú no `master` com 246 testes.

## Self-review

O contrato novo fica concentrado em uma seleção local, com testes da saída e
das falhas que poderiam emitir uma forma errada. A manutenção reutiliza o
layout A confirmado; retorno e modelos públicos não são alterados.
