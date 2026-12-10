# Unicred Cooperativa PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar geração CNAB 240 Unicred Cooperativa para pagamentos em conta.

**Architecture:** Criar um adaptador fino sobre `pagfor._cnab240`, compartilhando o contrato `PaymentRemittance` e concentrando apenas os campos específicos da Unicred. Gerar segmentos A e B para crédito interno, TED e DOC legado.

**Tech Stack:** Python, dataclasses existentes e pytest.

**Spec:** Fonte ACBr `PagFor.UnicredCooperativa.GravarTxtRemessa.pas`.

## Global Constraints

- Banco `136`, versão do arquivo `103`, versão do lote `042`, lote numérico `0001` e serviço `20`.
- A versão de lote `042` substitui a indicação inicial `045` após conferência do escritor ACBr. A agência vem da conta bancária informada.
- Registros físicos CNAB 240 em ASCII com CRLF e trailers coerentes.
- Usar `AccountPayment`; não implementar PIX/boleto/tributos neste incremento.
- DOC é legado e limitado a valor inferior a R$ 5.000,00.
- Sem marcador seguro de homologação: rejeitar `test_mode=True`.

## Review Focus

- Crédito interno deve exigir câmara `000`.
- TED e DOC devem usar códigos de câmara e finalidade compatíveis com o helper compartilhado.
- Misturar formas de lançamento em um lote deve falhar de forma atômica.
- Todos os registros devem ter 240 bytes e totais físicos corretos.
- Identificadores devem rejeitar texto não ASCII, valores grandes e documentos inválidos.

### Task 1: Adaptador Unicred Cooperativa

**Files:**
- Create: `src/pagfor/unicred_cooperativa.py`
- Modify: `src/pagfor/__init__.py`, `README.md`
- Create: `tests/test_pagfor_unicred_cooperativa.py`, `tests/test_example_pagfor_unicred_cooperativa.py`, `examples/generate_pagfor_unicred_cooperativa.py`

**Interfaces:**
- Consumes: `PaymentRemittance`, `AccountPayment`, `Company`, `Beneficiary`, `BankAccount` e helpers privados de `pagfor._cnab240`.
- Produces: `UnicredCooperativaPagForGenerator.generate(remittance) -> GenerationResult`.

- [x] **Step 1: Escrever testes em falha** para estrutura A+B, TED, DOC, erros atômicos e exemplo.
- [x] **Step 2: Executar os testes novos** e confirmar falha por adaptador ausente.
- [x] **Step 3: Implementar** `UnicredCooperativaPagForGenerator` com cabeçalho arquivo 103, lote 042 e segmentos A+B do ACBr.
- [x] **Step 4: Executar testes específicos e a suíte completa** com `C:\anaconda3\python.exe -m pytest -q -W error`.
- [x] **Step 5: Commitar** o incremento isolado.
