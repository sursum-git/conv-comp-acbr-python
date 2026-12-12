# Itaú Pix B05 Banking Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Converter o perfil ACBr de Pix Itaú por dados bancários em uma remessa B05 segura e explicitamente condicionada à homologação.

**Architecture:** itau.py separa o Pix por dados bancários antes do serializador genérico de chave, preservando o caminho atual byte a byte. A nova rota aceita somente conta corrente explícita e usa os helpers Pix existentes para campos comuns.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** docs/superpowers/specs/2026-12-11-itau-pix-b05-banking-data-design.md

## Global Constraints

- B05 só aceita pix_key=None, Beneficiary e BankAccount.account_type == "01".
- Manter arquivo/lote 081 e C/20/45/040, A.18–20 009, A.105–112 zeros e A.113–114 01.
- B repete o sequencial de A, usa B05, registro em B.18–32, TXID B.33–62, mensagem B.63–127, chave B.128–227 em branco.
- Rejeitar ISPB e modalidades None, PG/02 e 03; não implementar C nem retorno 45.
- Nunca alterar bytes do Pix por chave; documentar que B05 é conversão do ACBr e exige homologação.

## Review Focus

- O B do Itaú deve manter o mesmo sequencial físico de A, ao contrário dos demais adaptadores B05.
- pix_key=None deve usar dados bancários, enquanto chave vazia continua inválida.
- O segundo item inválido deve impedir conteúdo parcial e preservar sua referência no diagnóstico.
- TXID B05 deve respeitar 30 posições sem liberar TXID para o Pix por chave existente.
- A documentação não pode apresentar B05 como previsto pelo manual público SISPAG padrão.

---

### Task 1: Rota B05 de conta corrente

**Files:**
- Modify: src/pagfor/itau.py
- Modify: tests/test_pagfor_itau.py

**Interfaces:**
- Consumes: PixTransferPayment(beneficiary: Beneficiary, ..., pix_key=None).
- Produces: A/B Itaú de forma 45 com B05, sem alterar ItauPagForGenerator.generate() público.

- [x] **Step 1: Escrever testes RED de B05**

Adicionar fixture Pix com Beneficiary externo de conta corrente, pix_key=None, TXID e mensagem. Verificar lote, A.18–20/A.21–43/A.105–119, B05, inscrição, TXID, mensagem, chave em branco, sequencial repetido, total e trailer. Adicionar caso sem TXID.

- [x] **Step 2: Executar RED**

Run: C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_itau.py -k banking -W error

Expected: FAIL porque _transfer_b_fields() exige uma chave Pix.

- [x] **Step 3: Implementar a seleção B05 mínima**

Em src/pagfor/itau.py, introduzir helper privado para validar Beneficiary, banco COMPE diferente de 000, conta "01" e ISPB ausente; ele retorna o identificador 01 de A e os campos B05. Reutilizar _transfer_txid_message_fields para TXID/mensagem. Selecionar esse helper somente quando payment.pix_key is None; manter o caminho _transfer_b_fields() para chave.

- [x] **Step 4: Cobrir rejeições e verificar GREEN**

Cobrir favorecido sem conta, conta sem tipo, PG/02, 03, ISPB, banco 000, TXID/mensagem grandes e segundo item inválido. Rodar C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_itau.py -W error.

- [x] **Step 5: Commit seletivo da rota**

~~~powershell
git add src/pagfor/itau.py tests/test_pagfor_itau.py
git commit -m "feat(pagfor): adiciona Pix B05 Itaú"
~~~

### Task 2: Cobertura pública do perfil ACBr

**Files:**
- Modify: README.md
- Modify: docs/pagfor-cobertura.md
- Test: tests/test_pagfor_itau.py

**Interfaces:**
- Consumes: rota B05 da Task 1.
- Produces: orientação pública de uso e estado de homologação.

- [x] **Step 1: Documentar o uso e a ressalva de contrato**

Explicar pix_key=None, Beneficiary, conta 01, B05, TXID/mensagem, exclusões e homologação. Registrar a divergência entre o escritor ACBr/BBA e o manual SISPAG público e atualizar a célula Itaú da matriz.

- [x] **Step 2: Verificar referências e regressão**

Rodar git diff --check e C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_itau.py -W error.

- [x] **Step 3: Commit seletivo da documentação**

~~~powershell
git add README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta Pix B05 Itaú"
~~~

## Self-review

- A Task 1 contém seleção, posições, validação, atomicidade e regressão Pix por chave.
- A Task 2 torna a condição de homologação e a divergência documental visíveis sem ampliar o código.
- Nenhuma tarefa adiciona C, retorno Pix, ISPB ou modalidades bancárias sem confirmação de leiaute.
