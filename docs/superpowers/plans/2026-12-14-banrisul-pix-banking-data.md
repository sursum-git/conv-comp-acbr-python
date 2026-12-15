# Pix Banrisul por dados bancários Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar Pix Banrisul por dados bancários B05/COMPE sem mudar o Pix por chave existente.

**Architecture:** Um ramo privado de `_pix_segments()` seleciona B05 quando `pix_key is None`. Ele monta A e B com os helpers CNAB existentes, enquanto o caminho atual B01--B04 fica isolado. A documentação expõe explicitamente a variante B05/888 pendente de homologação.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-banrisul-pix-banking-data-design.md`

## Global Constraints

- Preserve byte a byte o caminho Banrisul Pix por chave (`B01`--`B04`).
- `pix_key=None` ativa B05 somente com câmara `009` e conta COMPE significativa.
- Aceite `account_type` `01`, `02` e `03`, conforme o domínio B05 do BanriPag 10.10.
- Recuse `ispb` no B05 até existir remessa homologada que resolva A.21--23 na câmara `888`.
- B05 exige `Beneficiary`, nome, CPF/CNPJ significativo e dados bancários completos. No banco `041`, valide a agência no formato `0AAAA` e o prefixo `000` da conta após o preenchimento à esquerda.
- Mantenha `message=""`; TXID é opcional e tem no máximo 35 posições.
- Execute a suíte integral antes da publicação e faça revisão independente antes de integrar em `master`.

## Review Focus

- Pix por chave com ISPB continua a produzir B01--B04 e câmara `888` sem regressão.
- B05 rejeita `IdentifiedParty`, conta zerada e DV combinado Banrisul inválido antes de emitir arquivo parcial.
- B05 aceita conta de pagamento `02` e preserva o código em B.68--123.
- O campo B.68--123 contém somente o tipo de conta e reservas, nunca a mensagem Pix.
- Totais e sequenciais físicos continuam corretos ao misturar B05 e Pix por chave no mesmo lote.

---

### Task 1: Serialização B05 COMPE e testes posicionais

**Files:**
- Modify: `src/pagfor/banrisul.py`
- Modify: `tests/test_pagfor_banrisul.py`

**Interfaces:**
- Consumes: `PixTransferPayment`, `Beneficiary`, `BankAccount`, `_account`, `_registration`, `_record`.
- Produces: `_pix_segments()` retorna A, B, forma `45` e centavos tanto para chave quanto para B05.

- [ ] **Step 1: Escrever os testes RED de B05**

Criar testes para conta corrente, conta de pagamento e poupança B05, afirmando A.18--73,
B.15--240, totais e sequência. Criar uma mistura B05/chave e uma tabela de
rejeições para favorecido sem conta, nome/documento/dados bancários zerados,
tipo ausente ou inválido, ISPB, mensagem, TXID longo e data passada.

- [ ] **Step 2: Rodar os testes para verificar RED**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_banrisul.py`

Expected: falha porque `pix_key=None` ainda é enviado ao validador de chaves.

- [ ] **Step 3: Implementar o ramo B05 em `_pix_segments()`**

Usar um helper privado local se necessário. Validar o contrato da especificação,
montar A com câmara `009` e o destino COMPE, montar B com `B05 ` e reservas em
branco, e preservar inalterado o ramo que possui chave.

- [ ] **Step 4: Rodar a regressão Banrisul**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_banrisul.py`

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/pagfor/banrisul.py tests/test_pagfor_banrisul.py
git commit -m "feat(pagfor): adiciona Pix Banrisul por dados bancarios"
```

### Task 2: Documentação de uso e limites homologatórios

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: o contrato B05 entregue na Task 1.
- Produces: documentação pública de Pix Banrisul por dados bancários COMPE.

- [ ] **Step 1: Documentar B05 COMPE**

Adicionar a forma 45 B05 na tabela Banrisul e explicar `pix_key=None`,
`Beneficiary`, tipos 01/02/03, dados obrigatórios, TXID e campos reservados.
Registrar a indicação de `000` em A.21–23 no leiaute anterior para `888` e a regra geral de COMPE no BanriPag 10.10. A rota B05/888 aguarda confirmação do convênio ou remessa homologada.

- [ ] **Step 2: Rodar documentação e suíte integral**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS sem regressões.

- [ ] **Step 3: Commit**

```powershell
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-14-banrisul-pix-banking-data-design.md docs/superpowers/plans/2026-12-14-banrisul-pix-banking-data.md
git commit -m "docs: documenta Pix Banrisul por dados bancarios"
```

## Self-review

- A Task 1 cobre cada regra de serialização e validação da especificação.
- A Task 2 cobre o contrato público e a variante B05/888 pendente de homologação.
- Os cinco itens de Review Focus aparecem nos testes da Task 1.
- Não há novo modelo público: os tipos existentes já expressam o contrato.
