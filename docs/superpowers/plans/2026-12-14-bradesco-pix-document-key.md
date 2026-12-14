# Pix Bradesco por chave CPF/CNPJ Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** aceitar a chave Pix CPF/CNPJ no adaptador Bradesco em paridade com o ACBr.

**Architecture:** reutilizar `_transfer_b_fields()` e retirar apenas a guarda local que bloqueia o tipo `03`. Nenhum novo serializador ou modelo será criado.

**Tech Stack:** Python 3, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-bradesco-pix-document-key-design.md`

## Global Constraints

- Manter conta completa, ISPB de oito dígitos e `account_type` válido.
- Aceitar CPF/CNPJ somente quando `pix_key == Beneficiary.tax_id`.
- Gerar `B03` com a chave em B.128–226, preservando A, trailers e B05.
- Documentar a omissão do manual e homologação Bradesco obrigatória.

## Review Focus

- CPF e CNPJ devem produzir código B03 e inscrição correta em B.18–32.
- A Informação 2 deve continuar contendo CPF/CNPJ, ISPB e tipo de conta.
- Chave CPF/CNPJ diferente da inscrição deve continuar falhando.
- Tipos 01/02/04 e B05 não podem mudar seus bytes.
- A documentação não deve prometer aceitação bancária sem homologação.

### Task 1: Serialização B03 e contrato

**Files:**
- Modify: `tests/test_pagfor_bradesco.py`
- Modify: `src/pagfor/bradesco.py`

**Interfaces:**
- Consumes: `PixTransferPayment`, `_transfer_b_fields()` e `Beneficiary` existentes.
- Produces: `BradescoPagForGenerator.generate()` aceita CPF/CNPJ como chave Pix igual ao documento do favorecido.

- [x] **Step 1: Escrever testes falhos para CPF e CNPJ**

Cobrir B03, B.18–32, B.33–127, B.128–226, Informação 2 de A e trailers.
Trocar o caso de rejeição da chave CPF coincidente por uma chave válida que
diverge da inscrição do favorecido.

- [x] **Step 2: Executar o teste novo e confirmar o RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k "document_key" -p no:cacheprovider`
Expected: FAIL com a mensagem de confirmação pendente no campo `pix_key`.

- [x] **Step 3: Remover somente a guarda artificial do tipo 03**

Permitir que `_transfer_b_fields()` classifique e serialize a chave CPF/CNPJ;
as validações de conta, ISPB e correspondência de documento permanecem.

- [x] **Step 4: Executar testes focados e regressão Bradesco**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -p no:cacheprovider`
Expected: PASS.

- [x] **Step 5: Commit**

Commit: `feat(pagfor): aceita chave Pix CPF CNPJ Bradesco`.

### Task 2: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-bradesco-pix-document-key.md`

**Interfaces:**
- Consumes: comportamento B03 validado na Task 1.
- Produces: limites e necessidade de homologação descritos ao integrador.

- [x] **Step 1: Atualizar a matriz e o guia Bradesco**

Indicar chave CPF/CNPJ como paridade ACBr e manter Pix sem conta como pendente.

- [x] **Step 2: Executar a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [x] **Step 3: Registrar evidências e commit**

Commit: `docs: documenta chave Pix CPF CNPJ Bradesco`.

### Revisão e publicação

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com RED, GREEN e suíte completa (nenhum achado).
- [x] Integrar em `master`, validar e publicar no repositório principal.

## Evidências

- Base Bradesco: `283 passed` com `tests/test_pagfor_bradesco.py`.
- Manual: Multipag Bradesco v6, G100/G101 e segmentos A/B.
- RED: `2 failed, 1 passed` nos contratos B03, por guarda local de `pix_key`.
- GREEN focado: `3 passed, 283 deselected` em `-k "document_key"`.
- Regressão Bradesco: `286 passed` em `tests/test_pagfor_bradesco.py`.
- Suíte completa: `3875 passed` em 101.11s.
- Revisão independente: nenhum achado Critical, Important ou Minor; pronto para merge técnico. Homologação bancária B03 continua pendente.
- Integração: fast-forward `bf84ed2..3e87e5f`; suíte na `master`: `3875 passed` em 185.87s; push publicado em `origin/master`.
