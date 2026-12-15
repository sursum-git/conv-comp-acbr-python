# Retorno de concessionárias Inter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler retornos Inter `077/107/C/20/11/046` de contas e tributos com código de barras para conciliação manual.

**Architecture:** Um helper interno centraliza a leitura do envelope Inter 107 e é usado pelos leitores A/B e O. Um módulo novo aceita somente O, reutiliza os campos posicionais de arrecadação e expõe modelos públicos próprios; o estado de baixa permanece sempre manual.

**Tech Stack:** Python 3, dataclasses imutáveis, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-inter-concession-return-design.md`

## Global Constraints

- Aceitar somente arquivo `077/107` e lotes `C/20/11/046` com O como único detalhe.
- Preservar texto, zeros à esquerda e ocorrências de Seu Número, Nosso Número e código de barras.
- Nunca marcar `is_settled=True`, mesmo com `production=True` e ocorrência `00`.
- Não alterar o contrato de retorno A/B existente nem aceitar serviço 22 como equivalente.
- Não adicionar dependências externas.

## Review Focus

- Um Nosso Número de 20 dígitos com zero inicial precisa chegar intacto ao chamador.
- Uma ocorrência `BD` ou `02` deve ser exposta e jamais liquidar o item.
- O total do trailer precisa bloquear a leitura quando divergir, em vez de retornar lote parcial.
- B, Z, W ou qualquer detalhe diferente de O deve causar falha estrutural.
- A extração do envelope não pode modificar a baixa automática já existente do retorno Inter A/B.

---

### Task 1: Envelope compartilhado e leitor O Inter

**Files:**
- Create: `src/pagfor/_inter_return.py`
- Create: `src/pagfor/inter_concession_return.py`
- Modify: `src/pagfor/inter_account_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_inter_concession_return.py`
- Test: `tests/test_pagfor_inter_account_return.py`

**Interfaces:**
- Consumes: bytes CNAB 240 `077/107` e `read_concession_return_fields(row)`.
- Produces: `parse_inter_concession_return(content: bytes, *, production: bool = False) -> InterConcessionReturn`.

- [ ] **Step 1: Escrever testes de falha para O, ocorrências e estrutura**

```python
result = pagfor.parse_inter_concession_return(content(batch(o(), o(seq=2))), production=True)
assert result.batches[0].payments[0].our_number == "00000000000000000042"
assert not result.batches[0].payments[0].is_settled
```

Adicionar testes para `BD`, `02` em O com movimento `000`, dois lotes, trailer `HA`, total ou sequência divergentes e B/Z inesperado; manter um teste de regressão A/B.

- [ ] **Step 2: Executar os testes novos e confirmar falha por API ausente**

Run: `python -m pytest tests/test_pagfor_inter_concession_return.py -q -p no:cacheprovider`

Expected: FAIL por ausência de `parse_inter_concession_return`.

- [ ] **Step 3: Implementar o envelope e o leitor exclusivo O**

Criar `read_inter_return(...)` para o envelope `107`, migrar o leitor A/B sem mudar sua API e criar dataclasses/parse O. Validar lote `C/20/11/046`, grupos físicos `O`, totais e ocorrências; expor campos do helper comum e fixar `is_settled=False`.

- [ ] **Step 4: Rodar os testes de retorno Inter**

Run: `python -m pytest tests/test_pagfor_inter_account_return.py tests/test_pagfor_inter_concession_return.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_inter_return.py src/pagfor/inter_concession_return.py src/pagfor/inter_account_return.py src/pagfor/__init__.py tests/test_pagfor_inter_concession_return.py
git commit -m "feat(pagfor): lê retorno de concessionárias Inter"
```

### Task 2: Documentação de uso e limites

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `parse_inter_concession_return` e suas dataclasses públicas.
- Produces: instrução de uso, posições principais e limite de conciliação manual.

- [ ] **Step 1: Documentar perfil, campos e ausência de baixa automática**

Registrar `077/107/C/20/11/046`, O exclusivo, Seu/Nosso Número, ocorrências e a exigência de homologação real.

- [ ] **Step 2: Verificar documentação e teste focal**

Run: `git diff --check && python -m pytest tests/test_pagfor_inter_concession_return.py -q -p no:cacheprovider`

Expected: exit 0.

- [ ] **Step 3: Commit**

```bash
git add README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta retorno de concessionárias Inter"
```

### Task 3: Verificação e publicação

**Files:**
- Verify: suíte completa e estado Git.

**Interfaces:**
- Consumes: Tasks 1 e 2.
- Produces: `master` e `origin/master` no commit publicado.

- [ ] **Step 1: Executar a suíte completa**

Run: `python -m pytest -q -p no:cacheprovider`

Expected: todos os testes passam.

- [ ] **Step 2: Revisar escopo**

Run: `git diff master...HEAD --check && git status --short`

Expected: sem whitespace inválido nem arquivo não relacionado.

- [ ] **Step 3: Mesclar e enviar para a principal**

Run: `git -C <main> merge --ff-only codex/pagfor-inter-concession-return && git -C <main> push origin master`

Expected: `master` e `origin/master` no mesmo commit.

## Self-Review

- Cobertura: Task 1 cobre envelope, campos, estrutura e regressão; Task 2 comunica a conciliação manual; Task 3 prova integração e publicação.
- Consistência: O usa campos de `read_concession_return_fields`; A/B preserva sua API.
- Proporção: a extração do envelope elimina duplicação sem generalizar regras financeiras de outros bancos.
