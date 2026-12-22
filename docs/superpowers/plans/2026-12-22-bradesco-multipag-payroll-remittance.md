# Folha de Pagamento Bradesco Multipag Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar folha Bradesco exclusiva em `237/089/C/30/01/045`, com A+B obrigatório por empregado.

**Architecture:** Criar uma rota dedicada no adaptador Bradesco que valida
explicitamente a intenção de folha antes de reutilizar a montagem atual de A,
B, header, lote e trailers. `generate()` mantém o serviço 20 de fornecedores;
o exemplo opt-in chama somente a nova API.

**Tech Stack:** Python 3.13, dataclasses imutáveis, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-22-bradesco-multipag-payroll-remittance-design.md`

## Global Constraints

- Expor somente `BradescoPagForGenerator.generate_payroll(remittance)`.
- Aceitar `AccountPayment` interno Bradesco, CPF válido, câmara `000` e conta
  corrente `None`/`01`.
- Emitir `237/089/C/30/01/045`, A+B por empregado e indicador de débito `01`.
- Manter o B convencional ACBr, inclusive B.233--240 em branco.
- Preservar byte a byte a rota existente de fornecedores e demais modalidades.
- Não implementar retorno, manutenção, cancelamento, multilote ou alegar
  homologação.
- Executar pytest com `-p no:cacheprovider`.

## Review Focus

- Conta externa, TED, DOC, Pix, ISPB ou conta de pagamento não pode cair em
  C/30 — teste parametrizado da Task 1.
- CNPJ, CPF inválido, agência zero ou conta zero do empregado devem falhar sem
  conteúdo parcial — testes de validação da Task 1.
- O lote deve emitir um B por A, sequências físicas crescentes, total somente
  de A e trailers corretos — teste de dois empregados da Task 1.
- O B.233--240 precisa permanecer em branco como no ACBr, sem herdar dados de
  Pix — teste posicional da Task 1.
- `generate()` não pode ser redirecionado para C/30 — teste de isolamento da
  Task 1 compara explicitamente C/20 e C/30.

---

### Task 1: Rota salarial Bradesco

**Files:**
- Create: `tests/test_pagfor_bradesco_payroll.py`
- Modify: `src/pagfor/bradesco.py`

**Interfaces:**
- Consumes: `PaymentRemittance`, `AccountPayment`, `Beneficiary` e helpers
  Bradesco existentes.
- Produces: `BradescoPagForGenerator.generate_payroll(remittance) -> GenerationResult`.

- [x] **Step 1: Escrever os testes vermelhos posicionais e de isolamento**

Use empresa Bradesco e empregado CPF `52998224725`. Espere header `089`, lote
`23700011C3001045 ` com indicador `01`, A/B de 240 posições, CPF no B,
B.233--240 em branco, sequências e totais de dois empregados (`25.13` e
`0.01`). Cubra que `generate()` continua em `C/20`.

- [x] **Step 2: Escrever os testes vermelhos de validação atômica**

Parametrize CPF/CNPJ, conta externa, agência/conta zero, poupança, câmara,
TED/DOC, finalidade, ISPB, conta de pagamento, wrapper, Pix, modo de teste e
lote com 50.000 itens. Um segundo empregado inválido deve retornar apenas o
diagnóstico com sua referência e conteúdo `None`.

- [x] **Step 3: Rodar o recorte vermelho**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_payroll.py -v`

Expected: FAIL porque `generate_payroll` ainda não existe.

- [x] **Step 4: Implementar `_payroll_segments` e `_build_payroll`**

Valide a forma salarial antes de chamar `_segments`; use CPF com
`valid_numeric_registration`, rejeite as rotas fora do perfil e preserve a
referência no `_InvalidField`. Monte header/lote `30/01/045` e finalize pelos
trailers compartilhados.

- [x] **Step 5: Expor `generate_payroll`**

Converta `_InvalidField` e `_InvalidRecordWidth` em `GenerationResult` com o
mesmo padrão de `generate()`, sem alterar sua assinatura.

- [x] **Step 6: Rodar os testes verdes e regressão Bradesco**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_payroll.py tests/test_pagfor_bradesco.py -v`

Expected: PASS; fornecedor, Pix, boleto, tributos, OP e manutenção Bradesco
permanecem verdes.

- [x] **Step 7: Commit**

```bash
git add src/pagfor/bradesco.py tests/test_pagfor_bradesco_payroll.py
git commit -m "feat(pagfor): adiciona folha bradesco multipag"
```

### Task 2: Exemplo e documentação pública

**Files:**
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Create: `docs/superpowers/specs/2026-12-22-bradesco-multipag-payroll-remittance-design.md`
- Create: `docs/superpowers/plans/2026-12-22-bradesco-multipag-payroll-remittance.md`

**Interfaces:**
- Consumes: `BradescoPagForGenerator.generate_payroll(remittance)` da Task 1.
- Produces: exemplo `--folha` e documentação do contrato/limites.

- [x] **Step 1: Escrever o teste vermelho do exemplo**

Execute `generate_pagfor_bradesco.py --folha folha.rem` em subprocesso e
verifique seis registros de 240 posições, detalhes A/B e lote `C/30/01/045`.

- [x] **Step 2: Rodar o teste do exemplo para confirmar o vermelho**

Run: `python -m pytest -p no:cacheprovider tests/test_example_pagfor_bradesco.py -k folha -v`

Expected: FAIL porque `--folha` ainda não existe.

- [x] **Step 3: Implementar `--folha` e atualizar a documentação**

Crie empregado fictício com CPF válido, selecione a API dedicada e documente
que a operação aceita apenas crédito interno em conta corrente, exige
homologação e ainda não cobre retorno/manutenção/multilote.

- [x] **Step 4: Rodar o exemplo e a suíte completa**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suíte.

- [x] **Step 5: Commit**

```bash
git add examples/generate_pagfor_bradesco.py tests/test_example_pagfor_bradesco.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-22-bradesco-multipag-payroll-remittance-design.md docs/superpowers/plans/2026-12-22-bradesco-multipag-payroll-remittance.md
git commit -m "docs(pagfor): documenta folha bradesco"
```

## Self-review

- Spec coverage: Task 1 cobre contrato, estrutura, limites, validações e
  isolamento; Task 2 expõe a API e registra seus limites.
- Step scan: cada passo produz uma alteração ou evidência verificável.
- Type consistency: Task 2 usa exatamente a assinatura pública produzida pela
  Task 1.
- Review Focus: os cinco riscos pertencem à Task 1 e têm testes descritos.
- Proportion: a rota reutiliza componentes existentes e não cria modelo novo.

## Execution Handoff

O usuário já determinou execução contínua, testes e publicação no repositório
principal. Executar nativamente nesta sessão, com revisão independente ao
final.
