# Caixa Order Payment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** gerar inclusão de Ordem de Pagamento Caixa forma `10` sem alterar os perfis A/B existentes.

**Architecture:** Um wrapper público torna explícitos o documento do favorecido que só existe em B.23 para OP e o tipo de conta A.18 que o manual não fixa para essa forma. O escritor Caixa extrairá a montagem A/B comum para manter formas `01/03/41` byte a byte iguais e criará a variante `10` apenas para o wrapper.

**Tech Stack:** Python 3.13, dataclasses imutáveis, pytest e CNAB 240 Caixa.

**Spec:** `docs/superpowers/specs/2026-12-16-caixa-order-payment-design.md`

## Global Constraints

- A API é `CaixaOrderPayment(payment, beneficiary_document, destination_account_type)` e é exportada por `pagfor`.
- A forma OP é somente inclusão homogênea no envelope `104/080/C/20/10/041`, com A+B e CRLF/240.
- O `AccountPayment` interno exige `transfer_method="OP"`, câmara `700`, `transfer_code=None` e `ispb=None`.
- B.23 recebe um identificador ASCII imprimível não vazio de até 15 posições; A.18 é explicitamente `"0"`, `"1"` ou `"2"`, sem default deduzido.
- Banco/agência/conta vêm do `Beneficiary.bank_account` informado pelo chamador; o adaptador não inventa zeros ou conta Caixa.
- Formas Caixa existentes `01/03/41` permanecem byte a byte compatíveis; OP não habilita cancelamento, retorno, baixa automática nem homologação.

## Review Focus

- O caminho legado não pode aceitar `AccountPayment(transfer_method="OP")` sem wrapper nem alterar B.23; testar a mesma remessa antes/depois da nova forma.
- B.23 deve ocupar exatamente 211--225, com o valor informado e 226--240 em branco; testar literal de 15 posições.
- A deve ter câmara `700`, tipo explícito de A.18, documento de seis posições e os dados bancários recebidos sem default; testar offsets literais.
- Lote misto, finalidade DOC, ISPB, câmara errada, tipo A.18 inválido e documento B.23 inválido devem falhar atomicamente; testar cada classe.
- Os métodos de cancelamento e leitores de retorno não podem passar a aceitar o wrapper; testar a fronteira pública.

---

### Task 1: Wrapper e remessa OP Caixa

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `src/pagfor/caixa.py`
- Modify: `tests/test_pagfor_caixa.py`

**Interfaces:**
- Consumes: `AccountPayment`, `Beneficiary.bank_account` e `CaixaPagForGenerator.generate(remittance)`.
- Produces: `CaixaOrderPayment` e lote `C/20/10/041` com A+B.

- [x] **Step 1: Escrever os testes vermelhos de OP e das fronteiras**

Adicionar fixture de `CaixaOrderPayment` com referência `28`, documento
`"FAV-42"` e tipo A.18 `"0"`. Cobrir offsets literais do header/lote/A/B,
sequência física, totais e a invariância da saída `01`. Cobrir todas as
rejeições em Review Focus e a rejeição do wrapper pelos métodos de
cancelamento.

- [x] **Step 2: Executar os testes focados para confirmar a falha**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_caixa.py -k "order_payment"`

Expected: FAIL porque `CaixaOrderPayment` e a forma Caixa `10` ainda não existem.

- [x] **Step 3: Implementar o wrapper, o serializer comum e a forma `10`**

Adicionar o dataclass/export público. Extrair a montagem A/B compartilhada
de `_segments`; preservar suas entradas atuais. Criar a rota do wrapper que
valida o contrato OP, seleciona forma `10`, serializa B.23 e mantém a
semântica atômica de `_build`. Não permitir wrapper em cancelamento.

- [x] **Step 4: Executar GREEN e regressão Caixa**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_caixa.py tests\test_pagfor_caixa_account_return.py`

Expected: PASS.

- [x] **Step 5: Criar o commit funcional**

Run: `git add src/pagfor/models.py src/pagfor/__init__.py src/pagfor/caixa.py tests/test_pagfor_caixa.py && git commit -m "feat(pagfor): adiciona OP Caixa"`

### Task 2: Exemplo e documentação operacional

**Files:**
- Modify: `examples/generate_pagfor_caixa.py`
- Modify: `tests/test_example_pagfor_caixa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/specs/2026-12-16-caixa-order-payment-design.md`
- Modify: `docs/superpowers/plans/2026-12-16-caixa-order-payment.md`

**Interfaces:**
- Consumes: `CaixaOrderPayment` da Tarefa 1.
- Produces: exemplo `--ordem-pagamento` e orientação sobre estrutura versus homologação.

- [x] **Step 1: Escrever o teste vermelho do exemplo OP**

Adicionar `--ordem-pagamento` à matriz do exemplo e afirmar forma `10`,
segmentos A/B, câmara `700`, tipo A.18 e B.23.

- [x] **Step 2: Executar o teste do exemplo para confirmar a falha**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_example_pagfor_caixa.py -k ordem_pagamento`

Expected: FAIL porque o argumento ainda não existe.

- [x] **Step 3: Implementar exemplo e documentação**

Adicionar o argumento do exemplo e o wrapper com todos os campos explícitos.
Documentar forma, B.23, A.18 explícito, ausência de defaults bancários,
cancelamento/retorno fora de escopo e homologação obrigatória. Atualizar a
matriz Caixa para incluir `10` somente como inclusão.

- [x] **Step 4: Executar a regressão de exemplos e Caixa**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_example_pagfor_caixa.py tests\test_pagfor_caixa.py`

Expected: PASS.

- [x] **Step 5: Criar o commit de documentação e exemplo**

Run: `git add examples/generate_pagfor_caixa.py tests/test_example_pagfor_caixa.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-caixa-order-payment-design.md docs/superpowers/plans/2026-12-16-caixa-order-payment.md && git commit -m "docs(pagfor): documenta OP Caixa"`

### Task 3: Revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-16-caixa-order-payment.md`

**Interfaces:**
- Consumes: tarefas 1--2 concluídas.
- Produces: implementação revisada e publicada em `master`.

- [x] **Step 1: Solicitar revisão independente da branch**

Revisar isolamento da forma `10`, B.23, tipo A.18 explícito, bytes legados,
limites de documentos e fronteira de homologação.

- [x] **Step 2: Corrigir achados Critical/Important por TDD e executar a suíte completa**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

- [x] **Step 3: Integrar por fast-forward no master e publicar**

Executar a suíte no `master`, fazer push e confirmar que `HEAD` e
`origin/master` apontam ao mesmo commit.

## Self-review

- A Tarefa 1 cobre os únicos campos específicos confirmados de OP e não
  inventa dados bancários ausentes no manual.
- A Tarefa 2 transforma todos os campos novos em exemplo executável e limita
  explicitamente a promessa operacional.
- A revisão verifica cada byte novo e protege todos os caminhos Caixa já
  publicados.

## Execução

O usuário já determinou execução contínua, testes, commits e push no
repositório principal. A execução será nativa nesta worktree com revisão
independente ao final.

## Resultado da revisão independente

- Não houve achados Critical ou Important.
- A suíte completa da branch passou com `4725 passed`.
- A suíte completa do `master` integrado passou com `4725 passed` antes da
  publicação.
- Menor, adiado: a anotação de `PaymentRemittance.payments` ainda não inclui
  `CaixaOrderPayment`. A geração funciona em tempo de execução; a correção de
  tipagem será tratada como manutenção isolada, sem ampliar esta entrega.
- A homologação e o aceite real continuam fora do escopo: dependem de convênio
  e arquivo/retorno reais da Caixa.
- O valor de A.18 permanece decisão explícita do chamador (`"0"`, `"1"` ou
  `"2"`), pois o manual não fixa uma escolha para OP.
- Baixa automática e leitura de retorno OP permanecem deliberadamente fora do
  escopo.
