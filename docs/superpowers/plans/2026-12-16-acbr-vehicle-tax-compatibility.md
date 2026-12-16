# ACBr Vehicle Tax Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor N5/IPVA, N6/DPVAT e N7/licenciamento no perfil opt-in de compatibilidade ACBr, sem anunciar homologação de banco.

**Architecture:** Um novo serializador compartilhado produz apenas o complemento veicular N5--N7 e devolve detalhes, forma e total. O módulo tributário existente passa a selecionar o serializador federal ou veicular; os envelopes já existentes reutilizam essa seleção, preservando regras de arquivo, lote e trailer próprias.

**Tech Stack:** Python 3, `dataclasses`, `pytest`, CNAB 240 FEBRABAN v10.11.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-vehicle-tax-compatibility-design.md`

## Global Constraints

- Aceitar os novos registros somente com `tax_profile="acbr_compatibility"`.
- Cada detalhe deve ter exatamente 240 posições ASCII e terminar com ocorrências em branco.
- Não alterar o comportamento dos serializadores específicos de BB, Itaú e Santander.
- Não declarar aceite, homologação ou suporte produtivo de qualquer banco sem arquivo aceito.
- Manter lotes homogêneos e erro atômico, sem conteúdo parcial.

## Review Focus

- `new_renavam` iniciado por zero deve preservar o zero físico nas 12 posições previstas.
- DPVAT e licenciamento precisam gravar opção `5`, sem aceitar um campo implícito errado.
- A retirada de CRLV do licenciamento não pode deslocar o novo RENAVAM ou a reserva final.
- Um lote com duas classes de guia não pode escolher silenciosamente a forma da primeira.
- O perfil deve continuar recusando mistura com DDA, Pix ou opções de arrecadação.

---

### Task 1: Núcleo N5--N7 e seleção tributária compartilhada

**Files:**
- Create: `src/pagfor/_cnab240_acbr_vehicle_tax.py`
- Modify: `src/pagfor/_cnab240_federal_tax.py`
- Modify: `tests/test_pagfor_acbr_federal_taxes.py`

**Interfaces:**
- Consumes: `IpvaPayment`, `DpvatPayment`, `LicensingPayment`, helpers `_record`, `_tax_id`, `_digits`, `_text`, `_date_field` e `_cents`.
- Produces: `_acbr_tax_batch_details(payments, bank, *, mixed_message)` e `_require_acbr_tax_payments(payments, *, mixed_message, limit=99999)` para os envelopes existentes.

- [x] **Step 1: Escrever testes falhos do núcleo para IPVA, DPVAT e licenciamento**

Adicionar fábricas de guia e parametrização em `tests/test_pagfor_acbr_federal_taxes.py` que chamem `_acbr_tax_batch_details` diretamente e verifiquem forma `25`/`27`/`26`, os offsets 111--230, largura 240, total, ocorrências em branco e `new_renavam` iniciado por zero.

- [x] **Step 2: Executar o teste para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_acbr_federal_taxes.py -k vehicle`
Expected: FAIL porque `_acbr_tax_batch_details` ainda não existe.

- [x] **Step 3: Implementar o serializador e o despacho compartilhado**

Criar `_cnab240_acbr_vehicle_tax.py` com a construção manual dos 120 caracteres de N5/N6/N7 e validar todos os dados usados. Em `_cnab240_federal_tax.py`, manter as funções federais compatíveis e acrescentar o despacho que aceita exatamente uma das seis classes tributárias, delegando por classe.

- [x] **Step 4: Executar os testes do núcleo**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_acbr_federal_taxes.py -k "vehicle or tax_profile"`
Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/_cnab240_acbr_vehicle_tax.py src/pagfor/_cnab240_federal_tax.py tests/test_pagfor_acbr_federal_taxes.py
git commit -m "feat(pagfor): adiciona tributos veiculares ACBr"
```

### Task 2: Integrar todos os envelopes de compatibilidade

**Files:**
- Modify: `src/pagfor/_cnab240_supplier.py`
- Modify: `src/pagfor/cecred.py`
- Modify: `src/pagfor/hsbc.py`
- Modify: `src/pagfor/unicred_cooperativa.py`
- Modify: `tests/test_pagfor_acbr_federal_taxes.py`

**Interfaces:**
- Consumes: `_acbr_tax_batch_details` e `_require_acbr_tax_payments` da Task 1.
- Produces: os geradores CECRED/Ailos, Cresol, Safra, Unicred e HSBC aceitam cada guia veicular no mesmo perfil explícito.

- [x] **Step 1: Escrever testes falhos de envelope e atomicidade**

Parametrizar os cinco geradores, verificando os layouts de arquivo/lote já publicados e que um lote IPVA+DPVAT falha com `content is None` e referência da segunda guia.

- [x] **Step 2: Executar o teste para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_acbr_federal_taxes.py -k "vehicle and (all_guides or mixed)"`
Expected: FAIL nos geradores que ainda chamam o caminho apenas federal.

- [x] **Step 3: Conectar o novo despacho aos envelopes**

Trocar somente os validadores e builders tributários internos pelos novos helpers, inclusive o `_TaxBatch042` da Unicred que não usa `_SupplierBatch`. Não alterar os campos de cabeçalho/lote de cada banco nem habilitar o perfil sem o opt-in existente.

- [x] **Step 4: Executar testes de integração**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_acbr_federal_taxes.py`
Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/_cnab240_supplier.py src/pagfor/cecred.py src/pagfor/hsbc.py tests/test_pagfor_acbr_federal_taxes.py
git commit -m "feat(pagfor): integra tributos veiculares nos perfis ACBr"
```

### Task 3: Cobertura publicada e regressão completa

**Files:**
- Modify: `docs/pagfor-cobertura.md`
- Modify: `README.md`
- Modify: `tests/test_pagfor_acbr_federal_taxes.py`

**Interfaces:**
- Consumes: geração N5--N7 integrada pela Task 2.
- Produces: matriz de cobertura que distingue estrutura de compatibilidade de aceite bancário.

- [x] **Step 1: Completar documentação de cobertura**

Marcar N5--N7 dos perfis CECRED/Ailos, Cresol, Unicred, HSBC e Safra como estrutura `acbr_compatibility` com homologação pendente; não trocar `H` por aceite produtivo.

- [ ] **Step 2: Rodar regressão relevante e suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_acbr_federal_taxes.py tests/test_pagfor_banco_do_brasil.py tests/test_pagfor_itau_tributos.py tests/test_pagfor_santander.py`
Expected: PASS.

Run: `C:\anaconda3\python.exe -m pytest -q`
Expected: PASS.

- [ ] **Step 3: Commit**

```powershell
git add docs/pagfor-cobertura.md README.md tests/test_pagfor_acbr_federal_taxes.py
git commit -m "docs(pagfor): delimita compatibilidade tributária veicular"
```
