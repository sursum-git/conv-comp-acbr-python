# Pix QR dinâmico com vencimento — Caixa Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessa Caixa forma 47 para QR Pix dinâmico com vencimento, usando o modelo de boleto existente.

**Architecture:** Um helper Pix valida a location CobV e o adaptador Caixa classifica o `BoletoPayment` como forma 47. A serialização reutiliza J/J52 e totalização compartilhados, com um wrapper local para regras de identidade, barcode e cabeçalho da Caixa.

**Tech Stack:** Python 3, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-caixa-pix-qr-dynamic-due-date-design.md`

## Global Constraints

- A forma 47 aceita exclusivamente QR dinâmico CobV, sem protocolo, até 77 caracteres.
- Preserve os bytes e diagnósticos das formas Caixa 30/31 e de todos os cancelamentos existentes.
- Gere somente J/J52, com registros ASCII de 240 posições e CRLF.
- Exija `Company` PJ e `BoletoPayment.payer` equivalente ao convenente somente no ramo 47.
- Não altere o leitor de retorno nem implemente cancelamento da forma 47.

## Review Focus

- Preserve maiúsculas e minúsculas da URL de 77 caracteres. Rejeite em `pix_key` URLs de 78 caracteres, com protocolo, com `/cob/`, com token `.` ou `..` e chaves estáticas.
- Grave até 30 caracteres ASCII imprimíveis de TXID. Grave espaços quando `pix_txid` estiver ausente, vazio ou contiver o marcador `***`.
- QR aceita barcode vazio/espaços/zeros, mas emite sempre 44 zeros e rejeita outro valor.
- CNPJ/nome divergentes do pagador e convenente devem falhar sem arquivo parcial; a forma convencional mantém pagador independente.
- Um lote misto 30/47, 31/47 ou A/47 deve ser atômico e não produzir conteúdo.
- Cancelamento de boleto deve continuar rejeitando QR, inclusive uma location válida CobV.

---

### Task 1: Forma 47 e testes posicionais

**Files:**
- Modify: `src/pagfor/_pix.py:43-51`
- Modify: `src/pagfor/caixa.py:1-100,173-260`
- Modify: `tests/test_pagfor_caixa.py:1-110,260-275`

**Interfaces:**
- Produces: helper interno para validar `location` dinâmica CobV e função local Caixa que retorna `(records, "47", cents)`.
- Consumes: `_boleto_segments`, `_pix_address_kind`, `BoletoPayment`, `Company` e os formatadores Caixa existentes.

- [ ] **Step 1: Escrever testes falhos**

Adicione casos posicionais de um e dois QR CobV: header `PIX`, lote 47,
J com zeros, J52 Pix, TXID opcional, totais e sequenciais. Inclua os erros
de URL, tamanho, prazo, barcode, pagador/convenente, sacador e misturas.

- [ ] **Step 2: Executar os testes para verificar falha**

Run: `C:\anaconda3\python.exe -m pytest tests\test_pagfor_caixa.py -q -W error -p no:cacheprovider`
Expected: FAIL porque a Caixa ainda rejeita qualquer campo Pix em boleto.

- [ ] **Step 3: Implementar o menor adaptador forma 47**

Em `_pix.py`, valide dynamic/CobV/tamanho 77 sem alterar validação de QR
dos demais bancos. Em `caixa.py`, use o helper somente para inclusão,
normalizando o barcode em zeros e usando `_boleto_segments` com J52 de
movimento branco e TXID opcional. Faça o header escrever `PIX` somente
na forma 47 e preserve cancelamento convencional.

- [ ] **Step 4: Executar os testes focados**

Run: `C:\anaconda3\python.exe -m pytest tests\test_pagfor_caixa.py -q -W error -p no:cacheprovider`
Expected: PASS sem avisos.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_pix.py src/pagfor/caixa.py tests/test_pagfor_caixa.py
git commit -m "feat(pagfor): adiciona Pix QR dinâmico da Caixa"
```

### Task 2: Documentação da forma 47

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Add: `docs/superpowers/specs/2026-12-11-caixa-pix-qr-dynamic-due-date-design.md`
- Add: `docs/superpowers/plans/2026-12-11-caixa-pix-qr-dynamic-due-date.md`

**Interfaces:**
- Consumes: contrato forma 47 entregue pela Task 1.
- Produces: instrução pública, cobertura e limites de homologação.

- [x] **Step 1: Documentar contrato e paridade**

Documentar `BoletoPayment`, arquivo e lote exclusivos, campos J/J52, marcador
`PIX`, identidade do pagador, limites de URL e TXID, omissão de `***` e as
divergências com o escritor Caixa do ACBr. Atualizar a linha 104 da matriz de
remessa. Registrar que cancelamento e leitura de retorno da forma 47 ficam
fora do escopo e que a homologação está pendente.

- [x] **Step 2: Verificar referências**

Run: `rg -n "CobV|forma 47|QR dinâmico" README.md docs\pagfor-cobertura.md`
Expected: os dois guias descrevem a cobertura Caixa.

Run: `git diff --check`
Expected: nenhum erro de espaço em branco.

- [x] **Step 3: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-11-caixa-pix-qr-dynamic-due-date-design.md docs/superpowers/plans/2026-12-11-caixa-pix-qr-dynamic-due-date.md
git commit -m "docs: documenta Pix QR dinâmico da Caixa"
```
