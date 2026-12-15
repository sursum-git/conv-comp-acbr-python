# Retorno Pix QR Santander Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler retorno Santander Pix QR da forma 47 para conferência, sem mudar a baixa dos boletos convencionais.

**Architecture:** O leitor atual ganha um ramo estrito para 47. Um modelo J52 Pix separa URL/chave e TXID de código de barras e J52 convencional, reutilizando controles físicos e financeiros existentes.

**Tech Stack:** Python 3.12+, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-santander-pix-boleto-return-design.md`

## Global Constraints

- A forma 47 aceita somente J, J52 Pix e Z opcional; B e J53 são erro estrutural.
- Aceitar versões `030` e `031` somente na forma 47; formas 30/31 continuam exigindo `030`.
- Itens 47 sempre têm `is_settled=False`, mesmo em produção com ocorrência `00`.
- Preservar o modelo e as regras 30/31; não criar API pública paralela.

## Review Focus

- TXID iniciado por `52` ou `53` continua J principal.
- Dois Pix sem código de barras não são duplicatas convencionais.
- Arquivo misto conserva liquidação 30/31 e não-liquidação 47.
- J52 ausente/repetido, B, J53 ou ordem inválida em 47 falha cedo.
- Reserva 211–240 do J52 Pix preserva espaços e não vira TXID.

---

### Task 1: Parser e contrato Pix do Santander

**Files:**
- Modify: `src/pagfor/santander_boleto_return.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `tests/test_pagfor_santander_boleto_return.py`

**Interfaces:**
- Consumes: `_physical_groups`, `_boleto_segment`, `check_total` e `SantanderBoletoReturnPayment`.
- Produces: `SantanderBoletoReturnPixJ52` e suporte 47 em `parse_santander_boleto_return()`.

- [ ] **Step 1: Escrever testes RED da forma 47**

```python
def test_santander_pix_qr_return_is_manual_even_when_confirmed():
    item = read(pix_j(txid="52TXID"), pix_j52(), z(seq=3), form="47", version="031")
    assert item.pix_txid == "52TXID"
    assert item.pix_j52 is not None
    assert item.barcode == ""
    assert item.is_settled is False
```

Cobrir URL/chave, reserva bruta, versões 030/031, arquivo misto, duplicatas, `production=False` e rejeições estruturais.

- [ ] **Step 2: Rodar os testes RED**

Run: `python -m pytest tests/test_pagfor_santander_boleto_return.py -q`

Expected: falha porque a forma 47 ainda é rejeitada.

- [ ] **Step 3: Implementar o modelo e o ramo da forma 47**

Adicionar `SantanderBoletoReturnPixJ52`, exportá-lo e separar 47 de 30/31 em `_batch`. Na forma 47, extrair TXID/J52 Pix nos offsets do desenho, proibir B/J53, manter `is_settled=False` e não deduplicar por `barcode` vazio ou compromisso convencional.

- [ ] **Step 4: Rodar os testes locais**

Run: `python -m pytest tests/test_pagfor_santander_boleto_return.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/santander_boleto_return.py src/pagfor/__init__.py tests/test_pagfor_santander_boleto_return.py
git commit -m "feat(pagfor): ler retorno Pix QR do Santander"
```

### Task 2: Documentação de cobertura

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `SantanderBoletoReturnPixJ52` do Task 1.
- Produces: cobertura pública correta da forma 47.

- [ ] **Step 1: Registrar a forma 47 como leitura manual**

Substituir a indicação de rejeição por suporte de conferência: J/J52 Pix obrigatório, Z opcional, versões 030/031, TXID e ausência de baixa automática/homologação.

- [ ] **Step 2: Verificar referências e regressão completa**

Run: `python -m pytest -q`

Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documentar retorno Pix QR Santander"
```

## Verificação final

- Rodar `python -m pytest -q` após ambos os commits.
- Conferir exportação pública, regressão 30/31 e casos estruturais 47 no diff.
