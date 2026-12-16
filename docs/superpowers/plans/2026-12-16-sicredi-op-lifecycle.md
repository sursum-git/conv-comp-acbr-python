# Sicredi OP Lifecycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir cancelamento e retorno A/B/Z da Ordem de Pagamento Sicredi forma `10` no perfil atual 089/045.

**Architecture:** O cancelador reconhece a forma `10` como mais uma variante A/B do perfil atual e reutiliza a reconstrução atômica existente. O leitor de conta amplia o domínio de forma e a validação de destino para OP, preservando o mesmo modelo de retorno e as condições conservadoras de baixa.

**Tech Stack:** Python 3, `dataclasses`, `pytest`, CNAB 240 Sicredi PagFor.

**Spec:** `docs/superpowers/specs/2026-12-16-sicredi-op-lifecycle-design.md`

## Global Constraints

- Aceitar somente `748/089/C/20/10/045` no perfil atual de OP.
- OP usa segmentos físicos `A/B` na inclusão e `A/B/Z` no retorno.
- A câmara de OP é `000`; banco destinatário deve ser numérico e identificável.
- Não alterar os contratos existentes das formas `01` e `41`.
- Não anunciar homologação ou suporte produtivo sem arquivo real aceito.

## Review Focus

- Uma OP gerada pelo adaptador com banco favorecido externo ainda deve poder ser cancelada e lida no retorno; os testes de Task 1 e 2 usam banco `341`.
- Câmara diferente de `000` deve impedir baixa de OP; Task 2 cobre retorno estruturalmente válido com câmara inválida.
- Grupo A/B/Z incompleto ou fora de ordem deve continuar rejeitado pela fronteira física; Task 2 mantém casos de complementos inválidos.
- O cancelamento de uma OP selecionada deve manter B, renumerar detalhes e recalcular trailers; Task 1 verifica os offsets e totais.
- A ocorrência `00` sem autenticação Z válida nunca deve marcar OP como liquidada; Task 2 cobre esse caso.

---

### Task 1: Cancelamento de OP atual

**Files:**
- Modify: `src/pagfor/_sicredi_cancellation.py`
- Modify: `tests/test_pagfor_sicredi_cancellation.py`

**Interfaces:**
- Consumes: `SicrediPagForGenerator.generate(..., account_layout="current_089_045")` e `cancellation(original_content, payer_references, last_file_sequence, generated_at)`.
- Produces: `generate_cancellation()` aceita a inclusão OP `C/20/10/045` e gera A/B de exclusão.

- [x] **Step 1: Escrever teste falho de cancelamento de OP gerada**

Adicionar uma OP de referência no teste e verificar que `generate_cancellation()` cria `999`, conserva B, reinicia o sequencial e atualiza total, quantidade física, NSA e data/hora.

- [x] **Step 2: Executar o teste para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_sicredi_cancellation.py -k order_payment`

Expected: FAIL porque o validador de origem aceita somente formas `01` e `41` de A/B.

- [x] **Step 3: Reconhecer `2010045` como origem A/B atual**

Em `_sicredi_cancellation.py`, incluir a forma `10` na identificação de conta atual. Em `sicredi_account_return._destination`, tratar forma `10` como câmara `000`, banco numérico e finalidade TED em branco, para que a validação comum de A/B aceite a OP sem afrouxar as formas existentes.

- [x] **Step 4: Executar os testes de cancelamento**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_sicredi_cancellation.py`

Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/_sicredi_cancellation.py src/pagfor/sicredi_account_return.py tests/test_pagfor_sicredi_cancellation.py
git commit -m "feat(pagfor): cancela OP atual Sicredi"
```

### Task 2: Retorno A/B/Z da OP

**Files:**
- Modify: `src/pagfor/sicredi_account_return.py`
- Modify: `tests/test_pagfor_sicredi_account_return.py`

**Interfaces:**
- Consumes: `_destination(row, form)` e o modelo `SicrediAccountReturnPayment` existente.
- Produces: `parse_sicredi_account_return(content, production=False)` aceita forma `10` e aplica a mesma regra conservadora de `is_settled`.

- [x] **Step 1: Escrever testes falhos de retorno OP**

Parametrizar A/B/Z de forma `10`, com banco `341` e câmara `000`, para verificar leitura e baixa em produção. Adicionar uma mutação de câmara `018` que preserva os campos, mas mantém `is_settled=False`.

- [x] **Step 2: Executar os testes para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_sicredi_account_return.py -k order_payment`

Expected: FAIL porque `_parse_batch` rejeita a forma `10`.

- [x] **Step 3: Aceitar forma `10` no parser de conta**

Adicionar `10` ao domínio do lote `C/20/.../045`; manter `A/B/Z`, controles de trailer, autenticação, totais e unicidade atuais. Ajustar a docstring e a mensagem de envelope para incluir OP.

- [x] **Step 4: Executar os testes de retorno de conta**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_sicredi_account_return.py`

Expected: PASS.

- [x] **Step 5: Commit**

```powershell
git add src/pagfor/sicredi_account_return.py tests/test_pagfor_sicredi_account_return.py
git commit -m "feat(pagfor): lê retorno de OP Sicredi"
```

### Task 3: Cobertura e regressão

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `tests/test_pagfor_sicredi.py`

**Interfaces:**
- Consumes: ciclo OP de cancelamento e retorno implementado nas Tasks 1 e 2.
- Produces: documentação publicada delimita o perfil atual, a baixa condicional e a homologação necessária.

- [x] **Step 1: Atualizar a documentação de OP Sicredi**

Substituir a limitação de inclusão-only por cancelamento selecionado e retorno A/B/Z, preservando o aviso de homologação e deixando manutenção fora do escopo.

- [ ] **Step 2: Rodar regressões relevantes e suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q tests/test_pagfor_sicredi.py tests/test_pagfor_sicredi_cancellation.py tests/test_pagfor_sicredi_account_return.py`

Expected: PASS.

Run: `C:\anaconda3\python.exe -m pytest -q`

Expected: PASS.

- [ ] **Step 3: Commit**

```powershell
git add README.md docs/pagfor-cobertura.md tests/test_pagfor_sicredi.py
git commit -m "docs(pagfor): fecha ciclo de OP Sicredi"
```

## Self-review

- O escopo de cancelamento, retorno e baixa condicional da especificação está mapeado às Tasks 1 e 2.
- As formas existentes `01` e `41`, grupo físico, câmara, banco externo, trailers e autenticação são exercitados pelos testes indicados.
- Não há nova API pública nem tipo de dado, portanto os tipos e nomes são os existentes.
- Manutenção, perfil legado, multilote e homologação foram explicitamente deixados fora do plano.
