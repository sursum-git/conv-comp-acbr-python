# Caixa Payroll Remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessa de folha Caixa `104/080/C/30/01/041` para os compromissos `02` e `06`.

**Architecture:** A rota dedicada `generate_payroll()` reaproveita validações, A/B e trailers Caixa, sem alterar a remessa de fornecedores. `CaixaPayrollPayment` une o `AccountPayment` ao `PostalAddress` exigido pelo segmento B. Um construtor explícito de headers de folha troca apenas compromisso/serviço/formulário e mantém o envelope padrão byte a byte onde ele é comum.

**Tech Stack:** Python 3.12, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-20-caixa-payroll-remittance-design.md`

## Global Constraints

- Aceitar exclusivamente compromisso `02` ou `06`, A+B, serviço `30`, forma `01` e versão `041`.
- Exigir `CaixaPayrollPayment` e endereço válido do empregado para preencher B.09–B.16.
- Manter `generate()` e cancelamentos de fornecedores no compromisso `01` sem alteração funcional.
- Executar pytest com `-p no:cacheprovider`.
- Não alegar aceite bancário, retorno, baixa, cancelamento ou manutenção de folha sem homologação real.

## Review Focus

- Compromisso `01` na rota de folha deve falhar, e `02`/`06` não podem entrar na rota de fornecedores.
- TED, DOC, Pix, ISPB, poupança e banco externo devem falhar antes de gerar conteúdo.
- A referência de seis posições deve ser positiva e consecutiva, inclusive no segundo empregado.
- A/B devem ter sequências físicas, total financeiro e trailers coerentes no limite de 49.999 empregados.
- Ambiente e NSA devem manter as validações Caixa já existentes.

---

### Task 1: Contrato posicional de folha

**Files:**
- Create: `tests/test_pagfor_caixa_payroll.py`

**Interfaces:**
- Consumes: `CaixaPagForGenerator(config).generate_payroll(remittance)`.
- Produces: fixtures de folha Caixa e contrato de offsets para a implementação.

- [x] **Step 1: Escrever testes vermelhos de compromisso 02/06, headers, A/B e trailers**

  Cobrir `104/080/C/30/01/041`, convênio completo no lote, referência de seis
  posições, valor de A, B neutro e total físico/financeiro.

- [x] **Step 2: Cobrir rejeições e atomicidade**

  Exercitar compromisso inadequado, modalidade externa, TED/DOC/Pix/ISPB,
  poupança, tipo de pagamento estranho, referência inválida/não consecutiva,
  ambiente/NSA e segundo empregado inválido.

- [x] **Step 3: Rodar o recorte vermelho**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_caixa_payroll.py -q`

  Expected: falha porque `generate_payroll` ainda não existe.

### Task 2: Gerador dedicado

**Files:**
- Modify: `src/pagfor/caixa.py`
- Test: `tests/test_pagfor_caixa_payroll.py`

**Interfaces:**
- Produces: `CaixaPagForGenerator.generate_payroll(remittance: PaymentRemittance | None) -> GenerationResult`.

- [x] **Step 1: Extrair o contexto comum de headers Caixa sem alterar a saída atual**

  Validar empresa, conta, convênio, ambiente, NSA e data/hora uma vez, com
  compromisso permitido parametrizado.

- [x] **Step 2: Implementar headers, segmentos e builder de folha**

  Emitir serviço `30`, forma `01`, versão `041`, A+B por empregado e trailers
  compartilhados; limitar a 49.999 empregados e preservar diagnósticos.

- [x] **Step 3: Rodar o recorte verde e regressão Caixa**

  Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_caixa_payroll.py tests/test_pagfor_caixa.py -q`

  Expected: PASS.

### Task 3: Documentação e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-caixa-payroll-remittance.md`

- [x] **Step 1: Documentar API, compromissos e limites de homologação**

- [x] **Step 2: Revisar, executar a suíte completa e publicar no `master`**
