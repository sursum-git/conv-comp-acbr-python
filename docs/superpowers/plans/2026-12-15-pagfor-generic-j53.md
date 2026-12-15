# Segmento J53 DDA compartilhado Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Emitir o segmento J53 de vínculo DDA em todos os sete adaptadores que herdam esse comportamento do escritor CNAB 240 do ACBr.

**Architecture:** Um helper interno centraliza validação, cálculo de capacidade e serialização do J53. Os dois batches genéricos recebem o sinal dda e acrescentam o registro ao resultado do callback existente; os bancos com montagem própria adotam o mesmo helper. Nenhuma estrutura de modelo nova é necessária porque BoletoPayment.dda_linked já existe.

**Tech Stack:** Python 3, dataclasses, pytest, serialização CNAB 240 sem dependências externas.

**Spec:** docs/superpowers/specs/2026-12-15-pagfor-generic-j53-design.md

## Global Constraints

- Aceitar dda: bool = False nos sete geradores novos; manter a assinatura pública Ailos compatível.
- Exigir booleanos estritos para dda e BoletoPayment.dda_linked.
- Emitir exatamente um J 0053 de 240 posições após J/J52 para cada boleto convencional selecionado.
- Usar empresa como pagador final e payment.payer como agregador; valor do título é contado uma única vez.
- Rejeitar pedido DDA em QR Pix, modalidades não boleto, manutenção Bradesco e acima de 99.999 detalhes antes da serialização.
- Preservar bytes para chamadas sem DDA e limites específicos de cada banco.
- Não publicar como homologado: documentação deve exigir homologação por convênio.

## Review Focus

- QR Pix com dda_linked=True não pode receber J53; teste no Task 1.
- Flag inválida no segundo título deve cancelar a geração inteira e apontar a referência; teste no Task 1.
- Um único J53 no limite de 99.999 detalhes deve ser aceito e dois devem ser recusados antes de gravar registros; teste no Task 1.
- J 0152 dos perfis Sicredi/Unicred deve continuar inalterado, recebendo J53 somente depois; teste no Task 2.
- Manutenção Bradesco não pode emitir ou ignorar silenciosamente J53; teste no Task 3.

---

### Task 1: Helper J53 e batches de fornecedores

**Files:**
- Modify: src/pagfor/_cnab240_boleto.py
- Modify: src/pagfor/_cnab240_supplier.py
- Modify: src/pagfor/cecred.py
- Modify: src/pagfor/cresol.py
- Modify: src/pagfor/inter.py
- Modify: src/pagfor/safra.py
- Test: tests/test_pagfor_cecred.py
- Test: tests/test_pagfor_cresol.py
- Test: tests/test_pagfor_inter.py
- Test: tests/test_pagfor_safra.py

**Interfaces:**
- Consumes: BoletoPayment.dda_linked, callback de boleto (payment, sequence) -> (records, form, cents).
- Produces: helper interno que valida/conta vínculo e acrescenta J53; _SupplierBatch.generate(remittance, *, dda=False).

- [ ] **Step 1: Write failing tests for selective and global DDA with one linked and one plain conventional title in Cresol, Inter and Safra**

Assert J/J52/J53 sequencing, 240 positions, company/payer fields, detail trailers and amount counted once. Add invalid flag, Pix and 99.999 physical-detail tests that name the bug each catches.

- [ ] **Step 2: Run the focused tests to verify they fail because the dda API/helper is absent**

Run: C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cresol.py tests/test_pagfor_inter.py tests/test_pagfor_safra.py

- [ ] **Step 3: Implement the shared helper and adopt it in Ailos and _SupplierBatch**

Keep callback signatures unchanged; append J53 from the physical length of the returned records. Preflight an all-boleto lot so no sequence larger than five digits is ever constructed.

- [ ] **Step 4: Expose dda through Cresol, Inter and Safra and run the focused tests**

Run the command from Step 2 plus tests/test_pagfor_cecred.py; expect all passing and byte-identical existing Ailos output.

- [ ] **Step 5: Commit**

    git add src/pagfor/_cnab240_boleto.py src/pagfor/_cnab240_supplier.py src/pagfor/cecred.py src/pagfor/cresol.py src/pagfor/inter.py src/pagfor/safra.py tests/test_pagfor_cecred.py tests/test_pagfor_cresol.py tests/test_pagfor_inter.py tests/test_pagfor_safra.py
    git commit -m "feat(pagfor): compartilha J53 DDA em fornecedores"

### Task 2: Perfil 042 para Unicred e Sicredi

**Files:**
- Modify: src/pagfor/_cnab240_transfer_042.py
- Modify: src/pagfor/unicred_cooperativa.py
- Modify: src/pagfor/sicredi.py
- Test: tests/test_pagfor_unicred_cooperativa.py
- Test: tests/test_pagfor_sicredi.py

**Interfaces:**
- Consumes: helper J53 e validação criados no Task 1.
- Produces: _TransferBatch042.generate(remittance, *, dda=False) e os dois wrappers públicos com a mesma opção.

- [ ] **Step 1: Write failing tests for selective and global DDA in Unicred and Sicredi**

Assert ordem J/J52/J53, sequência física, serviço do lote, totais e preservação dos limites de 10.000 títulos do Sicredi.

- [ ] **Step 2: Run the focused tests to verify the new dda parameter fails**

Run: C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_cooperativa.py tests/test_pagfor_sicredi.py

- [ ] **Step 3: Integrate the helper in _TransferBatch042 and pass dda through both wrappers**

Do not alter J 0152, service 03, or caminhos O-only/tributos do Sicredi.

- [ ] **Step 4: Run the focused tests and the Task 1 bank tests**

Run the command from Step 2 plus the Cresol, Inter and Safra test modules; expect all passing.

- [ ] **Step 5: Commit**

    git add src/pagfor/_cnab240_transfer_042.py src/pagfor/unicred_cooperativa.py src/pagfor/sicredi.py tests/test_pagfor_unicred_cooperativa.py tests/test_pagfor_sicredi.py
    git commit -m "feat(pagfor): adiciona J53 DDA em perfis 042"

### Task 3: Bradesco, Sicoob e documentação

**Files:**
- Modify: src/pagfor/bradesco.py
- Modify: src/pagfor/sicoob.py
- Modify: README.md
- Modify: docs/pagfor-cobertura.md
- Test: tests/test_pagfor_bradesco.py
- Test: tests/test_pagfor_sicoob.py

**Interfaces:**
- Consumes: helper J53 e validação criados no Task 1.
- Produces: suporte J53 para inclusões convencionais Bradesco/Sicoob e documentação de escopo/homologação.

- [ ] **Step 1: Write failing tests for títulos vinculados e comuns nos dois bancos**

Assert J/J52/J53, sequenciais, trailers e valor. Add a test that a solicitação DDA durante manutenção Bradesco retorna invalid_field, e cobertura de QR Pix incompatível.

- [ ] **Step 2: Run the focused tests to verify they fail before implementation**

Run: C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_bradesco.py tests/test_pagfor_sicoob.py

- [ ] **Step 3: Integrate J53 nas inclusões e documentar o contrato**

Use o helper, rejeite DDA para manutenção em vez de omitir o pedido, e deixe claro que a homologação do convênio continua obrigatória.

- [ ] **Step 4: Run focused and full regression tests**

Run: C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider

- [ ] **Step 5: Commit**

    git add src/pagfor/bradesco.py src/pagfor/sicoob.py README.md docs/pagfor-cobertura.md tests/test_pagfor_bradesco.py tests/test_pagfor_sicoob.py
    git commit -m "feat(pagfor): cobre J53 DDA em Bradesco e Sicoob"

