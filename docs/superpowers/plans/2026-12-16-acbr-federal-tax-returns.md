# ACBr Federal Tax Returns Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler N1/N2/N3 do leitor CNAB 240 base do ACBr para seis bancos, exclusivamente para conferência.

**Architecture:** Uma engine parametrizada valida perfis de envelope fixos e constrói dataclasses comuns. Seis wrappers públicos fornecem o perfil bancário; N é normalizado pelo helper já existente e B/W/Z são preservados como complementos físicos sem acionar baixa automática.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-federal-tax-returns-design.md`

## Global Constraints

- Aceitar somente perfis `085/088/045`, `133/087/012`, `269/020/020`, `422/103/000`, `136/103/042` e `077/103/000`.
- Aceitar apenas lote `C/22` e formas N1/N2/N3 `17`/`16`/`18`.
- Todo resultado fica em conferência: `is_settled=False`, sem parâmetro de produção.
- Preservar B/W/Z em bruto e rejeitar complemento órfão ou ordem física inválida.
- Não chamar a conversão de homologação nem inferir outro contrato bancário.

## Review Focus

- Perfil de um banco não pode aceitar cabeçalho, banco ou versão de outro perfil.
- A forma do lote e N.133–134 devem concordar antes de instanciar a guia.
- B/W/Z devem ficar ligados somente ao N anterior, com sequenciais físicos válidos.
- Trailer de lote e arquivo deve impedir uma leitura truncada ou com contagem divergente.
- Ocorrência `00` e Z não podem alterar `is_settled=False`.

---

### Task 1: Engine compartilhada, wrappers e cobertura posicional

**Files:**
- Create: `src/pagfor/_acbr_federal_tax_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_acbr_federal_tax_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `AcbrFederalTaxReturn`, `AcbrFederalTaxReturnBatch`, `AcbrFederalTaxReturnPayment`, `AcbrFederalTaxReturnGuide`, `AcbrFederalTaxReturnComplement`.
- Produces: seis `parse_<bank>_tax_return(content: bytes) -> AcbrFederalTaxReturn`.
- Consumes: `_read_rows`, `_read_lots`, `_physical_groups`, `_occurrences`, `_read_amount`, `_read_date` e `read_federal_tax_guide`.

- [x] **Step 1: Escrever testes RED parametrizados por perfil e forma**

Criar fixtures de 240 posições para os seis perfis e N1/N2/N3. Cobrir dados normalizados, B/W/Z repetíveis, ausência de baixa e envelopes/ordens inválidos.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_federal_tax_return.py -v -p no:cacheprovider`
Expected: FAIL porque as APIs ainda não existem.

- [x] **Step 3: Implementar engine e funções públicas**

Criar os dataclasses e perfis fixos. Validar header/trailer e grupos físicos; mapear N1/N2/N3 com `read_federal_tax_guide`; preservar B/W/Z; fixar `is_settled=False`.

- [x] **Step 4: Atualizar exports e documentação**

Exportar tipos e funções do pacote. Atualizar README e matriz, identificando a rota como conversão do leitor-base ACBr para conferência, sem homologação ou baixa.

- [x] **Step 5: Executar GREEN e regressão relacionada**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_federal_tax_return.py tests/test_pagfor_acbr_federal_taxes.py tests/test_pagfor_unicred_cooperativa.py tests/test_pagfor_inter.py -v -p no:cacheprovider`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-acbr-federal-tax-returns-design.md docs/superpowers/plans/2026-12-16-acbr-federal-tax-returns.md src/pagfor/_acbr_federal_tax_return.py src/pagfor/__init__.py tests/test_pagfor_acbr_federal_tax_return.py
git commit -m "feat(pagfor): lê retorno tributário base ACBr"
```

## Self-Review

- Os perfis fixos correspondem aos cabeçalhos dos escritores ACBr consultados.
- O resultado não habilita baixa automática nem se apresenta como retorno homologado.
- N1/N2/N3, complementos e falhas de envelope têm testes posicionais.
- As seis funções usam a mesma engine, sem cópia de parser.
