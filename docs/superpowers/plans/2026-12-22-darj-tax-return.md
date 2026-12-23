# Retorno DARJ N8 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler DARJ N8 de Bradesco, Santander e Sicoob para conferência segura, sem baixa automática.

**Architecture:** Um decoder interno comum interpreta somente os campos N8 confirmados pelo writer ACBr. Cada leitor tributário reaproveita o envelope, lotes, trailers e complementos já existentes, habilitando forma 21 exclusivamente no seu perfil bancário e anexando `DarjReturnGuide` ao pagamento.

**Tech Stack:** Python 3, dataclasses, Decimal, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-22-darj-tax-return-design.md`

## Global Constraints

- Aceitar somente Bradesco `089/C/22/21/040`, Santander `060/C/22/21/030` e Sicoob `087/C/22/21/012`.
- Manter N1--N7 e APIs públicas existentes compatíveis.
- Preservar N8, B, W e Z para conferência; não inferir liquidação de DARJ.
- `is_settled` de N8 é sempre `False`, inclusive com `production=True`.
- Não habilitar N8 nos parsers genéricos ou em outros bancos.

## Review Focus

- O header Bradesco precisa distinguir a versão `040` e débito em branco do perfil `012/01` existente.
- A forma 21 está no header; os bytes 133--134 do N8 são parte da inscrição estadual e não podem ser tratados como forma.
- O período de seis posições pode ser parcela; não pode virar uma data presumida.
- N8 com Z de aparência confirmada ainda precisa permanecer sem baixa em produção.
- O B novo do Sicoob deve respeitar sequência física e não quebrar a leitura histórica N/W/Z.

---

### Task 1: Decoder compartilhado e matriz N8

**Files:**
- Create: `src/pagfor/_darj_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_darj_tax_return.py`

**Interfaces:**
- Produces: `DarjReturnGuide` e `read_darj_return_guide(row: str) -> DarjReturnGuide`.
- Consumes: `_read_amount` e `_read_date` de `src/pagfor/_cnab240_return.py`.

- [x] **Step 1: Escrever testes falhos do decoder e dos três envelopes**

Criar linhas N8 literais com os quatro componentes monetários e testar os
três parsers desejados, afirmando os valores de `darj`, o período bruto e
`is_settled is False` em produção.

- [x] **Step 2: Executar para confirmar a falha**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_darj_tax_return.py -q`
Expected: FAIL porque forma 21 e `DarjReturnGuide` ainda não são aceitos.

- [x] **Step 3: Implementar o decoder N8**

Criar `DarjReturnGuide` com os slices fixados pela spec. Datas e valores
malformados tornam-se `None`; inscrição, origem e período permanecem brutos.
Exportar o tipo público em `pagfor`.

- [x] **Step 4: Executar o teste do decoder**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_darj_tax_return.py -q`
Expected: PASS.

### Task 2: Adaptadores Bradesco, Santander e Sicoob

**Files:**
- Modify: `src/pagfor/_bradesco_collection_return.py`
- Modify: `src/pagfor/bradesco_tax_return.py`
- Modify: `src/pagfor/santander_tax_return.py`
- Modify: `src/pagfor/sicoob_tax_return.py`
- Modify: `tests/test_pagfor_darj_tax_return.py`

**Interfaces:**
- Consumes: `DarjReturnGuide` e `read_darj_return_guide` da Task 1.
- Produces: `payment.darj` opcional e retorno N8 em cada parser autorizado.

- [x] **Step 1: Acrescentar testes falhos de perfil e complementos**

Cobrir versão e indicador de débito de cada banco, N8 sem Z, B/W/Z
preservados, B do Sicoob, totais divergentes, sequência física e forma 21
fora do perfil.

- [x] **Step 2: Executar para confirmar a falha**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_darj_tax_return.py -q`
Expected: FAIL porque os adaptadores não decodificam N8 nem preservam B no Sicoob.

- [x] **Step 3: Implementar somente os três perfis autorizados**

Adicionar versão e débito específicos ao helper Bradesco, ramificar N8 sem
usar os offsets N1--N4, adicionar forma 21 ao Santander e Sicoob, e manter
o estado de baixa sempre falso. Ampliar apenas a sequência física N8 Sicoob
para B/W/Z.

- [x] **Step 4: Executar regressões dos leitores tributários**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_darj_tax_return.py tests/test_pagfor_bradesco_tax_return.py tests/test_pagfor_santander_tax_return.py tests/test_pagfor_sicoob_tax_return.py -q`
Expected: PASS.

### Task 3: Documentação e validação final

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `tests/test_pagfor_darj_tax_return.py`

**Interfaces:**
- Consumes: os três parsers atualizados.
- Produces: limites explícitos de retorno DARJ e matriz de cobertura atualizada.

- [x] **Step 1: Escrever teste falho de não-baixa em produção**

Usar um N8 estruturalmente completo com Z para cada banco e afirmar que
nenhum pagamento torna-se liquidado.

- [x] **Step 2: Executar para confirmar a falha quando aplicável**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_darj_tax_return.py -q`
Expected: FAIL se algum adaptador ainda aplicar a regra de baixa comum.

- [x] **Step 3: Documentar API e limites**

Trocar as afirmações de ausência de leitor nos três bancos por exemplos de
`parse_*_tax_return`, `payment.darj` e conferência sem baixa. Atualizar a
matriz N8 com retorno estrutural e homologação pendente.

- [x] **Step 4: Executar suíte completa**

Run: `python -m pytest -p no:cacheprovider -q`
Expected: PASS sem falhas.

- [ ] **Step 5: Commit**

```powershell
git add src/pagfor/_darj_return.py src/pagfor/_bradesco_collection_return.py src/pagfor/bradesco_tax_return.py src/pagfor/santander_tax_return.py src/pagfor/sicoob_tax_return.py src/pagfor/__init__.py tests/test_pagfor_darj_tax_return.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-22-darj-tax-return-design.md docs/superpowers/plans/2026-12-22-darj-tax-return.md
git commit -m "feat(pagfor): adiciona retorno darj n8"
```
