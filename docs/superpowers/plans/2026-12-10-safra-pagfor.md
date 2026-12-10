# Safra PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar geração Safra CNAB 240 para pagamentos em conta.

**Architecture:** Estender `BankAccount` de modo retrocompatível com `account_type` opcional e criar adaptador Safra fino sobre os helpers CNAB existentes. O Safra usa a estrutura genérica A, mas possui conta de origem especial e segmento B próprio.

**Tech Stack:** Python, dataclasses e pytest.

**Spec:** Fonte ACBr `PagFor.Safra.GravarTxtRemessa.pas`.

## Global Constraints

- Banco `422`, arquivo `103`, versão de lote `000`, serviço `20`.
- A conta de origem deve ter tipo numérico de seis posições e número de até seis posições, conforme ACBr.
- Registros físicos CNAB 240 em ASCII, CRLF e totais corretos.
- Cobrir crédito interno, TED e DOC legado; lote homogêneo e erros atômicos.
- Não produzir remessa de homologação sem marcador seguro.

## Review Focus

- `account_type` deve ser retrocompatível com todos os adaptadores existentes.
- Cabeçalho e lote Safra devem posicionar tipo/número de conta conforme o fonte.
- Segmento B deve omitir ISPB no TED/DOC e preencher ISPB nos demais casos.
- A+B deve ter 240 bytes, sequência e trailers corretos.
- DOC acima do limite e mistura de modalidades devem falhar sem conteúdo parcial.

### Task 1: Modelo e adaptador Safra

**Files:**
- Modify: `src/pagfor/models.py`, `src/pagfor/__init__.py`, `README.md`.
- Create: `src/pagfor/safra.py`, testes e exemplo Safra.

**Interfaces:**
- `BankAccount.account_type: str | None = None`.
- `AccountPayment.ispb: str | None = None` corresponde a `SegmentoB.CodigoISPB`; no crédito interno, o padrão omitido é zero.
- `SafraPagForGenerator.generate(remittance) -> GenerationResult` recebe lote homogêneo de `AccountPayment`.

- [x] **Step 1: Escrever testes em falha** para o novo campo retrocompatível, posição dos campos Safra, TED/DOC e atomicidade.
- [x] **Step 2: Executar testes novos** e confirmar falha pelo adaptador ausente/campo não suportado.
- [x] **Step 3: Implementar** modelo e `SafraPagForGenerator` conforme ACBr.
- [x] **Step 4: Executar testes específicos e a suíte completa** com `C:\anaconda3\python.exe -m pytest -q -W error`.
- [x] **Step 5: Commitar** o incremento isolado.
