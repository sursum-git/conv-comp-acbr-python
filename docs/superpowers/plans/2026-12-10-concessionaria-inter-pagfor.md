# Concessionária Inter PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar um modelo público reutilizável para pagamentos a concessionárias e gerar o segmento O no Banco Inter.

**Architecture:** Introduzir `ConcessionPayment` em `models.py` e ampliar apenas o adaptador Inter, conforme o segmento O do ACBr. O modelo é genérico para os outros bancos que também implementam O.

**Tech Stack:** Python, dataclasses, helpers CNAB 240 e pytest.

**Spec:** `PagFor.Inter.GravarTxtRemessa.pas`, método `GeraSegmentoO`.

## Global Constraints

- Lote Inter de concessionária usa serviço de fornecedores `20` e forma `11` para contas e tributos com código de barras, conforme a seção 8.1 do manual do Inter.
- Segmento O tem 240 bytes, barcode de 44 posições e totais físicos corretos.
- O lote deve ser homogêneo; conta, boleto e concessionária não podem ser misturados.
- Dados inválidos ou segundo pagamento inválido não podem produzir remessa parcial.
- Não alterar bytes nem regras dos fluxos Inter existentes.

## Review Focus

- Validação de código de barras, datas, valores e referências.
- Campos exclusivos do segmento O ocupam as posições corretas do fonte ACBr.
- Contagem de registros, lote e arquivo em um e múltiplos pagamentos.
- Compatibilidade retroativa de `PaymentRemittance` e adaptadores existentes.
- Rejeição atômica de tipos mistos e campos fora de faixa.

### Task 1: Modelo e segmento O Inter

**Files:**
- Modify: `src/pagfor/models.py`, `src/pagfor/__init__.py`, `src/pagfor/inter.py`, `README.md`.
- Create/modify: testes e exemplo Inter.

**Interfaces:**
- `ConcessionPayment` é aceito em `PaymentRemittance.payments`.
- `InterPagForGenerator.generate(remittance) -> GenerationResult` aceita lote homogêneo de `ConcessionPayment`.

- [x] **Step 1:** escrever testes em falha para modelo e segmento O.
- [x] **Step 2:** executar os testes e observar a falha por API ausente.
- [x] **Step 3:** implementar modelo e serialização O baseada no ACBr.
- [x] **Step 4:** executar testes focados e a suíte completa.
- [x] **Step 5:** commit isolado.
