# Retorno Pix QR de boletos Bradesco Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor o J52 Pix do retorno Bradesco como campos estruturados, sem baixa automática.

**Architecture:** O leitor preserva o objeto convencional das formas 30/31 e ganha um objeto Pix exclusivo para a forma 47. O parser lê o J52 quando existir, preserva o conteúdo bruto e continua aceitando uma efetivação J/Z sem J52. A API pública reexporta a nova classe.

**Tech Stack:** Python 3, dataclasses imutáveis, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-bradesco-pix-boleto-return-design.md`

## Global Constraints

- Não mudar bytes ou critérios de baixa das formas 30/31.
- Pix da forma 47 nunca recebe `is_settled=True` neste incremento.
- Preservar `raw_j52` e não exigir J52 quando a efetivação vier em J/Z.
- Não adicionar dependências externas.

## Review Focus

- URL dinâmica de 79 posições e TXID de 30 posições devem manter todos os caracteres.
- Chave estática sem TXID deve resultar em TXID vazio, não em `None` ou em campo convencional.
- Um J/Z Pix sem J52 deve ser aceito e continuar manual.
- J52 convencional deve continuar preenchendo somente `j52` nas formas 30/31.
- Arquivo misto contendo Pix deve conservar a regra conservadora de conferência manual.

---

### Task 1: Contrato e leitura do J52 Pix Bradesco

**Files:**
- Modify: `src/pagfor/bradesco_boleto_return.py`
- Modify: `src/pagfor/__init__.py`
- Test: `tests/test_pagfor_bradesco_boleto_return.py`

**Interfaces:**
- Consumes: linhas J/J52/Z da forma `47` agrupadas por `_physical_groups`.
- Produces: `BradescoBoletoReturnPixJ52` e `BradescoBoletoReturnPayment.pix_j52`.

- [ ] **Step 1: Escrever testes que falham para J52 Pix estruturado e J/Z sem J52**

```python
assert item.pix_j52.pix_key == dynamic_url
assert item.pix_j52.pix_txid == txid_30
assert item.j52 is None and item.is_settled is False
assert j_z_item.pix_j52 is None and j_z_item.is_settled is False
```

- [ ] **Step 2: Executar os testes novos para confirmar a falha por ausência de `pix_j52`**

Run: `python -m pytest tests/test_pagfor_bradesco_boleto_return.py -q -p no:cacheprovider`

Expected: FAIL com ausência de `pix_j52` ou da classe pública.

- [ ] **Step 3: Implementar o modelo e a leitura da forma 47**

Criar `BradescoBoletoReturnPixJ52(sequence, payer, beneficiary, pix_key, pix_txid)`, ler `[131:210]` e `[210:240]` com `rstrip(" ")`, anexar `pix_j52` ao fim do dataclass de pagamento e reexportar a classe. Para a forma 47, preencher o novo campo somente se houver J52 e manter `j52=None`.

- [ ] **Step 4: Executar o arquivo de testes do retorno Bradesco**

Run: `python -m pytest tests/test_pagfor_bradesco_boleto_return.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/bradesco_boleto_return.py src/pagfor/__init__.py tests/test_pagfor_bradesco_boleto_return.py
git commit -m "feat(pagfor): estrutura J52 Pix no retorno Bradesco"
```

### Task 2: Documentar a disponibilidade para conferência manual

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: API pública `BradescoBoletoReturnPixJ52` concluída na Task 1.
- Produces: documentação do retorno Pix QR Bradesco e da limitação de homologação.

- [ ] **Step 1: Documentar posições e regra de conciliação**

Registrar URL/chave em 132–210, TXID em 211–240, aceitação de J/Z sem J52 e conferência manual obrigatória na forma 47.

- [ ] **Step 2: Verificar links e diff de documentação**

Run: `git diff --check && python -m pytest tests/test_pagfor_bradesco_boleto_return.py -q -p no:cacheprovider`

Expected: exit 0.

- [ ] **Step 3: Commit**

```bash
git add README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta retorno Pix Bradesco"
```

### Task 3: Verificação integrada e publicação

**Files:**
- Verify: suíte do projeto e histórico Git.

**Interfaces:**
- Consumes: Tasks 1 e 2.
- Produces: branch revisada, mesclada em `master` e enviada para `origin`.

- [ ] **Step 1: Executar a suíte completa**

Run: `python -m pytest -q -p no:cacheprovider`

Expected: todos os testes passam.

- [ ] **Step 2: Revisar escopo e integridade**

Run: `git diff master...HEAD --check && git status --short`

Expected: sem erro de whitespace e sem arquivo não relacionado.

- [ ] **Step 3: Mesclar e enviar para a principal**

Run: `git -C <main> merge --ff-only codex/pagfor-bradesco-pix-return && git -C <main> push origin master`

Expected: `master` e `origin/master` no mesmo commit.

## Self-Review

- Cobertura: Task 1 implementa e prova os quatro cenários de leitura; Task 2 comunica escopo; Task 3 prova integração e publicação.
- Consistência: `pix_j52` é opcional em todos os pontos; `j52` conserva significado convencional.
- Proporção: três tarefas independentes e sem alteração de remessa ou liquidação.
