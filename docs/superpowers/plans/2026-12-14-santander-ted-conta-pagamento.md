# TED Santander para Conta de Pagamento Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** gerar e ler a rota TED Santander para conta de pagamento, preservando a separação do lote e a conciliação manual.

**Architecture:** estender `BankAccount` de modo compatível e concentrar a seleção de rota no adaptador Santander. A remessa reutiliza A/B TED e acrescenta C; o leitor distingue serviço 20 de 23, preserva C e não baixa automaticamente o novo perfil.

**Tech Stack:** Python 3, `dataclasses`, `pytest`, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-santander-ted-conta-pagamento-design.md`

## Global Constraints

- `payment_account_number` é opcional e é o último campo de `BankAccount`.
- A rota aceita somente TED externo, câmara `018`, tipo de conta `02` e 20 dígitos no número de conta de pagamento.
- A/B/C usam sequência física crescente, mesmo que o writer ACBr atual repita B em C.
- Retorno `C/23` permanece sem baixa automática até homologação do convênio.
- Não adicionar dependências externas nem alterar sem necessidade os outros adaptadores.

## Review Focus

- Construções posicionais existentes de `BankAccount` devem manter os mesmos campos e comportamento; testar o novo valor apenas como último argumento/keyword na Tarefa 1.
- Um lote de 33.334 TEDs para conta de pagamento deve ser rejeitado antes de criar sequencial CNAB inválido; testar esse limite na Tarefa 1 sem materializar arquivo.
- Conta `02` em DOC, banco Santander, câmara diferente de `018`, ISPB ou número de 20 posições inválido deve falhar atomicamente; testar na Tarefa 1.
- Retorno `C/23` deve exigir B e C em ordem, preservar C e nunca liquidar; testar na Tarefa 2.
- TED convencional e Pix atuais precisam conservar bytes/baixa; executar suas regressões na Tarefa 1 e na Tarefa 2.

---

### Task 1: modelo e remessa C/23

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/santander.py`
- Test: `tests/test_pagfor_models.py`
- Test: `tests/test_pagfor_santander.py`

**Interfaces:**
- Consumes: `BankAccount`, `AccountPayment`, `_transfer()` e os registros A/B atuais.
- Produces: `BankAccount.payment_account_number: str | None` e remessa Santander `C/23/03/031` com `A/B/C` sequenciais.

- [x] **Step 1: escrever testes vermelhos do modelo e da remessa**

  Adicionar uma conta `account_type="02"` com `payment_account_number` e
  testar `C/23/03/031`, A.24–43, B, C.15–17/C.18–127/C.128–147, sequência
  `1/2/3`, totalizadores e dois pagamentos `1..6`. Cobrir o limite 33.333,
  lotes mistos e as rotas inválidas do Review Focus.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_models.py tests\test_pagfor_santander.py -k "payment_account" -p no:cacheprovider`

  Expected: FAIL porque o modelo/segmento C ainda não existem.

- [x] **Step 3: implementar a rota de conta de pagamento**

  Adicionar o campo opcional ao final de `BankAccount`. Alterar `_segments()`
  para devolver a sequência física completa e serviço do lote; na rota 02,
  montar A zerado, B TED atual e C do leiaute. Propagar serviço 23 ao
  cabeçalho, aplicar limite 33.333 e bloquear a mistura com C/20.

- [x] **Step 4: executar os testes do adaptador**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_models.py tests\test_pagfor_santander.py -p no:cacheprovider`

  Expected: PASS.

### Task 2: retorno C/23 sem baixa automática

**Files:**
- Modify: `src/pagfor/santander_account_return.py`
- Test: `tests/test_pagfor_santander_account_return.py`

**Interfaces:**
- Consumes: grupos físicos A/B/C e `BankAccount.payment_account_number` da Tarefa 1.
- Produces: `SantanderAccountReturnBatch.service`,
  `SantanderAccountReturnPayment.credited_payment_account` e
  `raw_c_complement`.

- [x] **Step 1: escrever testes vermelhos de retorno C/23**

  Criar retorno sintético `C/23/03/031` com A/B/C/Z, verificar serviço,
  número de C.128–147 e bruto C; exigir `is_settled=False`. Cobrir ausência
  de B/C, C fora de ordem, sequencial físico inválido e regressão C/20.

- [x] **Step 2: executar os testes novos para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander_account_return.py -k "payment_account" -p no:cacheprovider`

  Expected: FAIL porque o parser só aceita C/20 e grupos ABZ.

- [x] **Step 3: implementar leitura do serviço 23**

  Aceitar somente forma 03/versão 031 para serviço 23, agrupar `A/B/C/Z`,
  tornar B e C obrigatórios, preservar C e impedir baixa automática sem
  mudar as condições de C/20.

- [x] **Step 4: executar os testes de retorno Santander**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander_account_return.py -p no:cacheprovider`

  Expected: PASS.

### Task 3: exemplo e cobertura pública

**Files:**
- Modify: `examples/generate_pagfor_santander.py`
- Modify: `tests/test_example_pagfor_santander.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: rota `BankAccount(account_type="02", payment_account_number=...)` da Tarefa 1 e retorno da Tarefa 2.
- Produces: opção de exemplo `--ted-conta-pagamento` e documentação de uso/homologação.

- [x] **Step 1: escrever o teste vermelho do exemplo**

  Adicionar `--ted-conta-pagamento` ao teste de exemplo e esperar lote
  `C/23/03/031` e segmentos `ABC` com sequências físicas crescentes.

- [x] **Step 2: executar o teste para confirmar falha**

  Run: `C:\anaconda3\python.exe -m pytest -q tests\test_example_pagfor_santander.py -k "payment_account" -p no:cacheprovider`

  Expected: FAIL porque a opção ainda não existe.

- [x] **Step 3: implementar exemplo e documentação**

  Criar a opção com dados fictícios, documentar os campos, serviço 23,
  ausência de manutenção/baixa automática e homologação obrigatória. Atualizar
  a matriz como implementação confirmada pelo manual, com retorno manual.

- [x] **Step 4: executar regressões e a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

### Task 4: revisão, publicação e registro

**Files:**
- Modify: `docs/superpowers/plans/2026-12-14-santander-ted-conta-pagamento.md`

**Interfaces:**
- Consumes: alterações e testes das tarefas 1–3.
- Produces: feature revisada, integrada e publicada em `master`.

- [x] **Step 1: revisar toda a branch independentemente**

  Solicitar revisão somente leitura dos bytes A/B/C, sequenciamento, limite,
  validações e semântica de retorno manual.

- [x] **Step 2: corrigir achados Critical/Important por TDD e executar a suíte completa**

  Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

  Expected: PASS.

- [x] **Step 3: criar commit, integrar por fast-forward no master e publicar**

  Executar os testes novamente após o commit e no `master`; fazer push e
  confirmar `HEAD == origin/master`.

## Self-review

- A especificação é coberta pelas tarefas 1 (remessa), 2 (retorno), 3
  (interface/documentação) e 4 (revisão/publicação).
- As interfaces entre as tarefas usam nomes e campos definidos na tarefa
  anterior.
- Os cinco riscos de uso real estão mapeados no Review Focus e em testes
  das tarefas 1 ou 2.
- A decisão de corrigir o sequencial físico do ACBr está explícita no desenho,
  não é uma divergência silenciosa.

## Execução

O usuário já determinou execução contínua, com commits e push no repositório
principal. A implementação será nativa nesta sessão, com revisão independente
ao final.
