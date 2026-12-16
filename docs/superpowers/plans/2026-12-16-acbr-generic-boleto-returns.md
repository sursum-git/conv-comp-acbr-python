# ACBr Generic Boleto Returns Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ler J/J52/J53/Z do leitor CNAB-240 base do ACBr para cinco bancos, exclusivamente para conferência.

**Architecture:** Uma engine parametrizada valida envelopes fixos e cria dataclasses comuns. J abre grupos físicos; J52/J53/Z ganham leitura posicional, e J99/B/C/D/5 são preservados brutos. Cinco wrappers fornecem apenas o perfil bancário e nenhuma rota pode liquidar um pagamento.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-acbr-generic-boleto-returns-design.md`

## Global Constraints

- Aceitar somente os cinco bancos e combinações arquivo/lote descritas no desenho.
- Aceitar somente `C/20`, formas `30` e `31`, e registros de 240 posições.
- Preservar complementos físicos sem deduzir semântica de banco; `is_settled=False` sempre.
- Decodificar os valores HSBC pelo perfil local de 13 posições, não pelos offsets monetários genéricos.
- Não adicionar modo de produção, baixa, manutenção, Pix 47 ou homologação.
- Corrigir a associação física de J53 sem reproduzir a omissão do laço base do ACBr.

## Review Focus

- Cresol forma 30/000 e 31/040 não podem aceitar a versão uma da outra.
- HSBC precisa manter valores do seu J específico sem usar os offsets padrão por engano.
- J52/J53/Z nunca podem ficar ligados a outro J ou a um complemento órfão.
- Repetições de complemento precisam ser preservadas, não sobrescritas por dicionário.
- Banco, tipo de arquivo, trailer e contador físico devem impedir entrada truncada ou cruzada.
- Ocorrência `00`, Z ou Ctrl-Z terminal não podem habilitar liquidação.

---

### Task 1: Engine compartilhada, wrappers e cobertura posicional

**Files:**
- Create: `src/pagfor/_acbr_boleto_return.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_acbr_boleto_return.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `AcbrBoletoReturn`, `AcbrBoletoReturnBatch`, `AcbrBoletoReturnPayment`, `AcbrBoletoReturnJ52`, `AcbrBoletoReturnJ53`, `AcbrBoletoReturnAuthentication` e `AcbrBoletoReturnComplement`.
- Produces: cinco `parse_<bank>_boleto_return(content: bytes) -> AcbrBoletoReturn`.
- Consumes: `BoletoFields`, `BoletoReturnParty`, `_boleto_segment`, `_read_rows`, `_read_lots`, `_occurrences`, `_read_amount` e `_read_date`.

- [x] **Step 1: Escrever testes RED dos perfis e grupos físicos**

Criar fixtures CNAB-240 para todas as combinações permitidas. Cobrir J normalizado, J52/J53/Z, repetição, Ctrl-Z, ausência de baixa e envelopes/ordens/contagens inválidos.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_boleto_return.py -v -p no:cacheprovider`
Expected: FAIL porque as APIs ainda não existem.

- [x] **Step 3: Implementar engine e funções públicas**

Criar dataclasses, perfis e agrupamento físico. Validar file/lote e converter campos J/J52/J53/Z; preservar os demais complementos e fixar `is_settled=False`.

- [x] **Step 4: Atualizar exports e documentação**

Exportar tipos e funções. Documentar compatibilidade ACBr para conferência, incluindo a exceção Cresol e exclusão de Pix/baixa.

- [x] **Step 5: Executar GREEN e regressão relacionada**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_acbr_boleto_return.py tests/test_pagfor_cecred.py tests/test_pagfor_cresol.py tests/test_pagfor_hsbc.py tests/test_pagfor_safra.py tests/test_pagfor_unicred_cooperativa.py -v -p no:cacheprovider`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-acbr-generic-boleto-returns-design.md docs/superpowers/plans/2026-12-16-acbr-generic-boleto-returns.md src/pagfor/_acbr_boleto_return.py src/pagfor/__init__.py tests/test_pagfor_acbr_boleto_return.py
git commit -m "feat(pagfor): lê boletos base ACBr"
```

## Self-Review

- Os perfis formam uma tabela por forma, especialmente na Cresol.
- O resultado não se apresenta como retorno homologado ou pronto para baixa.
- J53, complementos repetidos e envelope inválido têm testes posicionais.
- Cinco APIs usam a mesma engine, sem cópia do parser.
