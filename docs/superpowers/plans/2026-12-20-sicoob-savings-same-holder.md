# Sicoob: Poupanca e TED da Mesma Titularidade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar as formas Sicoob `05` e `43` por `AccountPayment`, sem alterar as rotas ja suportadas.

**Architecture:** Concentrar a selecao da forma convencional em
`src/pagfor/sicoob.py`, reutilizando A/B e o finalizador CNAB existentes. O
montador compartilhado deve manter cada lote homogeneo pela forma emitida,
evitando que o ultimo item reescreva semanticamente o cabecalho.

**Tech Stack:** Python, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-20-sicoob-savings-same-holder-design.md`

## Global Constraints

- Manter `AccountPayment` como API publica.
- Preservar formas Sicoob `01`, `03`, `41` e `45`.
- Nao declarar homologacao bancaria; testes sao posicionais e sinteticos.
- Executar pytest com `-p no:cacheprovider`.

## Review Focus

- Poupanca externa nunca pode cair em TED ou em `05`.
- TED de fornecedor e TED da empresa devem gerar `41` e `43`, respectivamente.
- Um lote misto `01`/`05` ou `41`/`43` deve falhar antes de emitir conteudo.
- ISPB, conta de pagamento e tipo de conta sem contrato nao podem ser ignorados.
- Pix e folha devem preservar a selecao atual de forma.

---

### Task 1: Selecao e isolamento das novas formas

**Files:**
- Modify: `tests/test_pagfor_sicoob.py`
- Modify: `src/pagfor/sicoob.py`
- Modify: `src/pagfor/_cnab240_boleto.py`

**Interfaces:**
- Consumes: `AccountPayment`, `BankAccount`, `_registration()` e o montador
  `_account_or_boleto_details()`.
- Produces: remessas `C/20/05/045` e `C/20/43/045` com A/B fisicos.

- [x] **Step 1: Escrever testes vermelhos posicionais**

Cobrir poupanca interna `05`, TED mesma titularidade `43`, lote misto de
formas e entradas convencionais sem contrato. Usar os bytes de A/B e do
cabecalho como expectativa independente.

- [x] **Step 2: Rodar os testes vermelhos**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_sicoob.py -q`

Expected: FAIL porque a selecao atual ainda devolve `01` e `41` e permite
mistura de formas que compartilham o mesmo metodo.

- [x] **Step 3: Implementar a classificacao convencional**

Criar validacao local de conta convencional no Sicoob; usar CPF/CNPJ CNAB
normalizado para escolher `43`, e usar `05` somente para poupanca interna.
Passar a identidade da empresa ao serializador de fornecedores. Fazer o
montador compartilhado comparar `form` entre itens de conta.

- [x] **Step 4: Rodar testes focados verdes**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_sicoob.py -q`

Expected: PASS.

### Task 2: Uso e cobertura

**Files:**
- Modify: `examples/generate_pagfor_sicoob.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-sicoob-savings-same-holder.md`

**Interfaces:**
- Consumes: as formas produzidas na Task 1.
- Produces: exemplo executavel e limites operacionais documentados.

- [x] **Step 1: Atualizar exemplo e documentacao**

Acrescentar modos explicitos de poupanca e TED propria ao exemplo e registrar
envelopes, dados exigidos, separacao de lote e necessidade de homologacao.

- [x] **Step 2: Executar regressao completa**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suite.

- [x] **Step 3: Revisar e publicar**

Fazer revisao independente, corrigir achados relevantes com testes, integrar
em `master`, testar o recorte Sicoob no `master`, fazer push e confirmar o
remoto.

Concluído em `a9e2c98`: a revisão independente encontrou e a implementação
passou a rejeitar TED para banco COMPE `000`; os testes cobrem CPF, câmara de
poupança e as duas ordens de mistura. A suíte completa passou com 5.408 testes,
o recorte Sicoob no `master` passou com 295 testes e o remoto confirmou o SHA
publicado.
