# Banrisul Pix QR Code Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar e aceitar para conferência a forma `47` de Pix por QR Code do BanriPag.

**Architecture:** O adaptador Banrisul seleciona o QR quando há dados Pix em
`BoletoPayment`. Ele reaproveita `_boleto_segments` para montar J e J52 Pix,
com extensões pequenas e opt-in para os campos opcionais BanriPag; o caminho
convencional continua em `_conventional_boleto`. O parser restringe somente a
estrutura de retorno da forma 47, sem prometer baixa automática.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-banrisul-pix-qr-design.md`

## Global Constraints

- Forma QR: serviço `20`, forma `47`, versão BanriPag `107`, exatamente J e J52 Pix por pagamento.
- `pix_key` ocupa J52 `[131:210]`; TXID ocupa `[210:240]`, é obrigatório para QR estático e opcional no dinâmico.
- QR aceita somente barcode vazio, 44 brancos ou 44 zeros; campos financeiros do J permanecem obrigatórios e positivos.
- Pagador é obrigatório; beneficiário e seu nome podem ser inteiramente vazios no QR; `sacador_avalista` é rejeitado.
- Não mudar `models.py`, não serializar J52 convencional na forma 47 e não alterar bytes das formas 30/31.
- Retorno 47 preserva o único J52 Pix e nunca marca `is_settled=True`.
- Homologação BanriPag do convênio continua obrigatória.

## Review Focus

- QR puro deve possuir somente dois detalhes físicos, com sequenciais J/J52 e trailers que os contem corretamente.
- Chave ou TXID isolados, e TXID ausente em chave estática, devem falhar antes de produzir conteúdo.
- Beneficiário vazio deve gerar espaços nos campos opcionais, mas pagador vazio ou parcialmente informado deve falhar.
- Barcode de título, sacador/avalista, campos financeiros zerados e mistura de formas devem falhar sem arquivo parcial.
- Boletos 30/31 e retorno híbrido 30/31 devem conservar J52 convencional e comportamento existentes.

---

### Task 1: Forma 47 BanriPag, retorno e interface pública

**Files:**
- Create: `.gitignore`
- Create: `docs/superpowers/specs/2026-12-14-banrisul-pix-qr-design.md`
- Create: `docs/superpowers/plans/2026-12-14-banrisul-pix-qr.md`
- Modify: `src/pagfor/_cnab240_boleto.py`
- Modify: `src/pagfor/banrisul.py`
- Modify: `src/pagfor/banrisul_boleto_return.py`
- Modify: `tests/test_pagfor_banrisul.py`
- Modify: `tests/test_pagfor_banrisul_boleto_return.py`
- Modify: `examples/generate_pagfor_banrisul.py`
- Modify: `tests/test_example_pagfor_banrisul.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `BoletoPayment`, `_boleto_segments(...)`, `_pix_address_kind(...)`, `BanrisulPagForGenerator.generate(...)`.
- Produces: `_boleto(payment, sequence) -> tuple[list[str], str, int]` que retorna forma `47` para QR puro e mantém `30`/`31` para boleto convencional.

- [ ] **Step 1: Escrever os testes RED da forma 47 e do retorno**

Adicionar em `tests/test_pagfor_banrisul.py` QR estático e URL dinâmica, verificando `C/20/47/107`, dois detalhes físicos, posições do J52, sequenciais, totais, barcode vazio/zerado e beneficiário opcional. Adicionar rejeições de dados Pix, barcode, valores, sacador/avalista e mistura de formas. Em `tests/test_pagfor_banrisul_boleto_return.py`, cobrir um J52 Pix obrigatório e rejeição do segundo complemento em forma 47. Atualizar o teste CLI com `--pix-qr`.

- [ ] **Step 2: Executar os testes RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_banrisul.py tests\test_pagfor_banrisul_boleto_return.py tests\test_example_pagfor_banrisul.py -p no:cacheprovider`

Expected: FAIL porque Banrisul encaminha dados Pix ao J52 convencional e o exemplo não conhece `--pix-qr`.

- [ ] **Step 3: Implementar a forma 47 mínima e reutilizável**

Estender `_boleto_segments` com flags opt-in que aceitem barcode e beneficiário vazios apenas para QR. Em `banrisul._boleto`, validar chave/URL com `_pix_address_kind`, exigir TXID no estático, permitir TXID opcional no dinâmico e serializar J mais J52 Pix com movimento `01`, sem J52 convencional. Restringir o parser de retorno 47 a exatamente um J52 e manter `is_settled=False`.

- [ ] **Step 4: Executar GREEN e regressões direcionadas**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_banrisul.py tests\test_pagfor_banrisul_boleto_return.py tests\test_example_pagfor_banrisul.py -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Documentar e verificar toda a suíte**

Adicionar `--pix-qr` ao exemplo, documentar contrato e homologação no README e marcar a matriz Banrisul como implementada. Rodar `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider` e `git diff --check`.

- [ ] **Step 6: Commit seletivo**

Adicionar somente os arquivos desta tarefa, nunca `.superpowers/`, e criar commits convencionais separados para planejamento, implementação e testes/documentação quando forem úteis à revisão.
