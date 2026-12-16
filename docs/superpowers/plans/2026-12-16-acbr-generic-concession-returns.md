# ACBr Generic Concession Returns Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler O/W/5/Z do retorno-base ACBr para cinco bancos, exclusivamente para conferência.

**Architecture:** Uma engine parametrizada valida perfis de arquivo/lote imutáveis e cria dataclasses comuns. O abre cada grupo; W, 5 e Z seguem associados fisicamente, Z recebe leitura posicional e todos os complementos continuam disponíveis em bruto. HSBC troca apenas o decoder de O para separar o indicador `N` de Nosso Número.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-generic-concession-returns-design.md`

## Global Constraints

- Aceitar somente `085/088/C/22/11/045`, `133/087/C/22/11/012`, `269/020/C/20/13/020`, `422/103/C/22/11/000` e `136/103/C/20/11/042`.
- Aceitar somente retorno tipo `2`, linhas de 240 posições e Ctrl-Z no final do arquivo.
- Preservar W, 5 e Z físicos, sem interpretar W/5; `is_settled=False` sempre.
- Decodificar HSBC com Nosso Número de 19 posições e preservar o indicador posterior em `raw_reserved`.
- Não oferecer `production`, baixa, manutenção, Pix, Unimed Lavras nem perfis arbitrários de geração.

## Review Focus

- HSBC não pode incluir o indicador `N` em Nosso Número; o teste do perfil HSBC cobre isso.
- W/5/Z devem pertencer ao O anterior, inclusive com repetições e ordem física não canônica; o teste de dois Os cobre a associação.
- Um W/5/Z órfão, sequência física inválida ou trailer divergente precisa falhar; o teste de envelopes inválidos cobre cada caso.
- CECRED/Cresol/Safra não podem aceitar os perfis de boleto/conta de outro serviço; a matriz de perfis e os casos cruzados cobrem isso.
- `00`, Z e Ctrl-Z não podem alterar `is_settled`; o caso completo com Z e Ctrl-Z cobre isso.

---

### Task 1: Engine compartilhada, wrappers e cobertura posicional

**Files:**
- Create: `src/pagfor/_acbr_concession_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_acbr_concession_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `ConcessionReturnFields`, `read_concession_return_fields`, `AccountReturnBatch`, `_read_rows`, `_read_lots`, `_occurrences`, `_read_amount` e `_read_date`.
- Produces: `AcbrConcessionReturn`, `AcbrConcessionReturnBatch`, `AcbrConcessionReturnPayment`, `AcbrConcessionReturnAuthentication`, `AcbrConcessionReturnComplement`.
- Produces: `parse_cecred_concession_return`, `parse_cresol_concession_return`, `parse_hsbc_concession_return`, `parse_safra_concession_return`, `parse_unicred_concession_return`.

- [x] **Step 1: Escrever testes RED dos perfis e grupos físicos**

Criar fixtures CNAB-240 para todos os cinco envelopes. Cobrir O normalizado, indicador HSBC, W/5/Z repetidos, associação entre dois Os, Ctrl-Z, ausência de baixa e envelopes/ordens/contagens inválidos.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_concession_return.py -v -p no:cacheprovider`
Expected: FAIL porque as APIs ainda não existem.

- [x] **Step 3: Implementar engine e funções públicas**

Criar dataclasses, perfis, agrupamento físico que aceita W/5/Z repetidos depois de O e parser de envelope. Converter O e Z, preservar complementos e fixar `is_settled=False`.

- [x] **Step 4: Atualizar exports e documentação**

Exportar os tipos e wrappers. Documentar os cinco perfis de conferência, o caso HSBC, as exclusões e a ausência de homologação/baixa.

- [x] **Step 5: Executar GREEN e regressão relacionada**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_concession_return.py tests/test_pagfor_cecred.py tests/test_pagfor_cresol.py tests/test_pagfor_hsbc.py tests/test_pagfor_safra.py tests/test_pagfor_unicred_cooperativa.py -v -p no:cacheprovider`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-acbr-generic-concession-returns-design.md docs/superpowers/plans/2026-12-16-acbr-generic-concession-returns.md src/pagfor/_acbr_concession_return.py src/pagfor/__init__.py tests/test_pagfor_acbr_concession_return.py
git commit -m "feat(pagfor): lê arrecadação base ACBr"
```

## Self-Review

- Os perfis são restritos aos envelopes comprovados, sem reutilizar opções genéricas de remessa.
- O resultado não promete retorno homologado, produção ou baixa.
- HSBC, W/5/Z repetidos e grupos físicos inválidos possuem testes posicionais.
- Cinco APIs usam a mesma engine, sem cópia do parser.
