# Remessa tributária federal Inter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas Inter `077/103/C/22` para GPS, DARF e DARF Simples com o perfil explícito de compatibilidade ACBr.

**Architecture:** Um modo especializado em `_SupplierBatch` reutiliza os N1/N2/N3 federais e mantém separado o modo tributário amplo que também aceita N5–N7. `InterPagForGenerator` resolve o perfil antes da seleção Pix e só então escolhe o layout atual quando não há opt-in tributário.

**Tech Stack:** Python 3.13, dataclasses imutáveis, pytest.

**Spec:** `docs/superpowers/specs/2026-12-22-inter-federal-tax-remittance-design.md`

## Global Constraints

- O perfil público é exclusivamente `tax_profile="acbr_compatibility"`.
- A saída aceita somente `077/103/C/22/(17|16|18)/000`, com 240 bytes por registro.
- O lote é homogêneo e aceita somente GPS, DARF ou DARF Simples; N5–N7 ficam fora do perfil Inter.
- DDA, Pix e qualquer modalidade não tributária devem falhar sem conteúdo parcial.
- A emissão é local e testada; aceite/homologação Inter não é prometido.

## Review Focus

- Um Pix com `tax_profile` precisa falhar no perfil tributário, nunca cair no arquivo `107/046` — teste em Task 1.
- N5/N6/N7 devem permanecer rejeitados apesar de o núcleo ACBr amplo aceitá-los em outros bancos — teste em Task 1.
- Uma guia federal inválida depois de uma válida não pode produzir conteúdo parcial — teste em Task 1.
- `dda=True` deve ser rejeitado antes de serializar qualquer registro — teste em Task 1.
- A ausência de `tax_profile` não pode alterar os bytes dos perfis Inter existentes — teste de regressão em Task 1.

---

### Task 1: Perfil tributário federal Inter

**Files:**
- Modify: `src/pagfor/_cnab240_supplier.py`
- Modify: `src/pagfor/inter.py`
- Test: `tests/test_pagfor_inter.py`

**Interfaces:**
- Consumes: `_require_acbr_federal_tax_payments`, `_acbr_federal_tax_batch_details` e `_resolve_acbr_federal_tax_compatibility`.
- Produces: `InterPagForGenerator.generate(remittance, *, dda=False, tax_profile: str | None = None) -> GenerationResult` para N1/N2/N3.

- [ ] **Step 1: Write the failing tests**

Adicione factories GPS, DARF e DARF Simples e testes que esperam `077/103/C/22/17|16|18/000`, complementos N completos, totais/trailers de cinco registros e erros atômicos para perfil ausente/inválido, N5–N7, Pix, mistura, DDA, guia posterior inválida e 100.000 guias.

- [ ] **Step 2: Run the focused tests to verify they fail**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_inter.py -k tax -v`
Expected: FAIL because `tax_profile` is not accepted or the current supplier layout rejects tax guides.

- [ ] **Step 3: Implement the specialized federal-tax mode**

Adicione um flag interno distinto para N1/N2/N3 em `_SupplierBatch`; ele valida com `_require_acbr_federal_tax_payments` e serializa com `_acbr_federal_tax_batch_details`. Adicione helper que resolve o perfil explícito e use-o em `InterPagForGenerator` antes do desvio Pix. O helper deve retornar `None` quando não houver perfil para preservar a seleção atual.

- [ ] **Step 4: Run focused tests to verify they pass**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_inter.py -k tax -v`
Expected: PASS.

- [ ] **Step 5: Run the Inter regression suite**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_inter.py -v`
Expected: PASS with existing Pix, conta, boleto e concessionária unchanged.

- [ ] **Step 6: Commit**

```bash
git add src/pagfor/_cnab240_supplier.py src/pagfor/inter.py tests/test_pagfor_inter.py
git commit -m "feat(pagfor): adiciona tributos federais inter"
```

### Task 2: Documentação e exemplo da remessa

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Create: `docs/superpowers/specs/2026-12-22-inter-federal-tax-remittance-design.md`
- Create: `docs/superpowers/plans/2026-12-22-inter-federal-tax-remittance.md`
- Modify: `examples/generate_pagfor_inter.py`
- Test: `tests/test_pagfor_inter.py`

**Interfaces:**
- Consumes: `InterPagForGenerator.generate(..., tax_profile="acbr_compatibility")` da Task 1.
- Produces: exemplo CLI com `--tributo gps|darf|darf-simples` e documentação pública atualizada.

- [ ] **Step 1: Write the failing example tests**

Adicione testes que executem o exemplo com cada valor de `--tributo` e validem cinco linhas de 240 bytes, lote `07700011C22`, forma correta e versão `000`.

- [ ] **Step 2: Run the example tests to verify they fail**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_inter.py -k example -v`
Expected: FAIL because the CLI does not accept `--tributo`.

- [ ] **Step 3: Implement the CLI and update public coverage text**

Crie os três objetos de guia já usados em testes, passe o perfil explícito ao gerador e substitua a afirmação de que o Inter só lê retorno tributário por emissão e retorno para conferência, ambos dependentes de homologação.

- [ ] **Step 4: Run example and documentation-adjacent tests**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_inter.py -k example -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-22-inter-federal-tax-remittance-design.md docs/superpowers/plans/2026-12-22-inter-federal-tax-remittance.md examples/generate_pagfor_inter.py tests/test_pagfor_inter.py
git commit -m "docs(pagfor): documenta tributos inter"
```

## Self-Review

- Spec coverage: Task 1 cobre perfil, leiaute, limites e rejeições; Task 2 cobre uso público e matriz de cobertura.
- Step scan: cada passo produz uma mudança ou evidência única e verificável.
- Type consistency: a assinatura pública definida na Task 1 é a mesma consumida pelo exemplo na Task 2.
- Review Focus: os cinco riscos listados pertencem à Task 1 e recebem testes explícitos.
- Proportion: dois entregáveis independentes, sem criar modelos ou opções fora do perfil Inter.

## Execution Handoff

O usuário já determinou execução contínua e publicação no repositório principal. Executar nativamente nesta sessão, com revisão independente ao final.
