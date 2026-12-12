# Pix B05 Santander — conta poupança Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar Pix Santander por dados bancários para conta poupança sem alterar os caminhos já suportados.

**Architecture:** A validação de dados bancários passa a aceitar `account_type="03"`. O serializador B05 grava o tipo explícito no campo Informação 12, enquanto o A já usa `PP` para conta poupança. Testes posicionais protegem A, B e a compatibilidade da conta corrente; a documentação descreve o recorte e a homologação.

**Tech Stack:** Python 3, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-santander-pix-b05-poupanca-design.md`

## Global Constraints

- Use `PixTransferPayment` com `pix_key=None`, `Beneficiary` e banco COMPE; não crie API nova.
- Para `account_type="03"`, A.225–226 é `PP`, B.15–16 é `05`, B.128–129 é `03` e B.130–226 é branco.
- Preserve byte a byte o B05 atual de `account_type=None` e `"01"`.
- Mantenha rejeitados `account_type="02"`, `ispb` e `pix_txid` neste perfil.
- Não implemente segmento C, ISPB ou QR Code nesta entrega.
- Teste primeiro, observe a falha, faça a alteração mínima e rode a suíte completa sem avisos.
- Documente que a aceitação de produção exige homologação do convênio Santander.

## Review Focus

- Conta poupança deve preencher exatamente `PP` no A e `03` no B; teste posicional da nova rota.
- Conta corrente explícita e implícita devem manter B.128–226 todo em branco; teste de regressão existente.
- Conta de pagamento (`02`) deve continuar falhando sem gerar conteúdo; teste de rota rejeitada.
- ISPB e TXID devem continuar falhando para B05; teste de rota rejeitada existente.
- Um segundo pagamento inválido deve manter a geração atômica; teste de geração sem conteúdo existente.

---

### Task 1: Serializador, testes e documentação de B05 poupança

**Files:**
- Modify: `src/pagfor/santander.py`
- Modify: `tests/test_pagfor_santander.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `PixTransferPayment`, `Beneficiary` e `BankAccount` existentes.
- Produces: `SantanderPagForGenerator.generate()` com B05 de poupança válido.

- [ ] **Step 1: Escrever o teste de falha para poupança B05**

Adicione um teste que passe `pix_key=None` e `account_type="03"`, verifique
`PP` no A.225–226, `B05` e `03` em B.128–129, e confirme os 97 brancos
restantes de B.130–226.

- [ ] **Step 2: Rodar o teste e confirmar a falha pela rejeição de `account_type`**

Run: `python -m pytest tests/test_pagfor_santander.py::test_santander_pix_banking_data_writes_b05_savings_account -q -W error -p no:cacheprovider`

Expected: FAIL por `account_type`, antes de haver alteração de produção.

- [ ] **Step 3: Implementar a variação mínima em `src/pagfor/santander.py`**

Aceite `"03"` na validação B05 e faça `_pix_banking_data_b_fields` derivar
o campo Informação 12 do tipo de conta: `"03" + 97` brancos para poupança,
ou os 99 brancos já usados por corrente/ausente. Preserve todas as outras
validações.

- [ ] **Step 4: Rodar os testes Santander e a suíte completa**

Run: `python -m pytest tests/test_pagfor_santander.py -q -W error -p no:cacheprovider`

Expected: PASS sem avisos.

Run: `python -m pytest -q -W error -p no:cacheprovider`

Expected: PASS sem avisos.

- [ ] **Step 5: Atualizar README e matriz de cobertura**

Descreva o preenchimento `PP`/`03`, preserve as limitações de conta de
pagamento, ISPB e TXID, cite o manual e registre a necessidade de
homologação.

- [ ] **Step 6: Commit**

```bash
git add src/pagfor/santander.py tests/test_pagfor_santander.py README.md docs/pagfor-cobertura.md docs/superpowers
git commit -m "feat(pagfor): adiciona Pix B05 poupança Santander"
```
