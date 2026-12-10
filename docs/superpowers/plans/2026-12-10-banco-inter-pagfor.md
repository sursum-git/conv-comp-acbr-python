# Banco Inter PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar geração Banco Inter CNAB 240 para pagamentos em conta e boletos.

**Architecture:** Criar adaptador próprio apoiado nos helpers CNAB existentes. Reutilizar os modelos `AccountPayment` e `BoletoPayment`; o pagamento a concessionárias (segmento O) fica em incremento posterior por exigir modelo público específico.

**Tech Stack:** Python, dataclasses existentes e pytest.

**Spec:** Fonte ACBr `PagFor.Inter.GravarTxtRemessa.pas`.

## Global Constraints

- Banco `077`, arquivo `103`, lote numérico `0001`, versão de lote `000` do ACBr e serviço `20` para pagamento a fornecedores.
- Crédito em conta usa forma `01`. TED e DOC histórico usam `03`. Cobranças usam `30` (Inter), `31` (outro banco) ou `47` (QR Code).
- Registros físicos CNAB 240 em ASCII, CRLF e totais corretos.
- O segmento B segue Febraban 10.7. Cobrança QR usa J, J52 convencional e J52 Pix, com chave obrigatória e TXID opcional (manual Inter V1.20, seções 4 e 7.4).
- Lotes de conta e boleto não podem ser misturados.
- Não produzir remessa de homologação sem marcador seguro do leiaute.

## Review Focus

- Crédito interno, TED e DOC legado devem ser validados antes da emissão do arquivo.
- Segmentos J/J52 devem manter as posições de PIX e os dados das partes.
- Cabeçalhos de arquivo/lote e trailers devem refletir serviço e quantidade física.
- Entrada de tipo de pagamento não suportado deve falhar sem conteúdo parcial.
- Todo registro deve ter 240 bytes ASCII e CRLF.

### Task 1: Adaptador Banco Inter

**Files:**
- Create: `src/pagfor/inter.py`, testes e exemplo correspondentes.
- Modify: `src/pagfor/__init__.py`, `README.md`.

**Interfaces:**
- Consumes: `PaymentRemittance` com lote homogêneo de `AccountPayment` ou `BoletoPayment`.
- Produces: `InterPagForGenerator.generate(remittance) -> GenerationResult`.

- [x] **Step 1: Escrever testes em falha** para A+B, J+J52 convencional/PIX, envelopes, trailers e atomicidade.
- [x] **Step 2: Executar os testes novos** e confirmar falha por adaptador ausente.
- [x] **Step 3: Implementar** `InterPagForGenerator` a partir do fonte ACBr.
- [x] **Step 4: Executar testes específicos e a suíte completa** com `C:\anaconda3\python.exe -m pytest -q -W error`.
- [x] **Step 5: Commitar** o incremento isolado.
