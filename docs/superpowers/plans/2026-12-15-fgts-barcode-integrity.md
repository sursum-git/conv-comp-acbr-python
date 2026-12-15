# Integridade do código de barras FGTS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Validar integralmente os códigos ópticos FGTS nas remessas O/W1 de Bradesco, Santander e Sicoob.

**Architecture:** Um helper interno de FGTS combina as verificações estruturais já existentes para arrecadação com o mapeamento receita/convênio. Cada adaptador conserva suas regras próprias de receita e usa o helper antes de criar o segmento O. A alteração fica limitada às três remessas, seus testes e documentação pública.

**Tech Stack:** Python 3, `Decimal`, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-15-fgts-barcode-integrity-design.md`

## Global Constraints

- Não alterar classes públicas, assinaturas de `generate`, retornos, baixa ou manutenção.
- Aplicar somente a `FGTSPayment` de Bradesco, Santander e Sicoob; `ConcessionPayment` genérico continua permissivo.
- Validar `payment_amount` antes de `barcode`, mantendo a prioridade de diagnóstico da Caixa.
- Exigir 44 dígitos, prefixo `85`, indicador `6` ou `8`, DAC geral, valor e mapeamento receita/convênio definidos na spec.
- Preservar a normalização de receitas curtas e os leiautes O/W1, totais e sequenciais existentes.
- Testes devem ser escritos e observados falhar antes da implementação; executar a suíte completa antes de concluir.

## Review Focus

- Códigos com segmento `4` (telecomunicação), mas 44 dígitos, devem falhar em `barcode`; cobrir nos três adaptadores.
- Um DAC geral alterado deve falhar mesmo quando o valor e o convênio são corretos; cobrir nos três adaptadores.
- Uma guia de receita `0327|0337|0345` deve exigir `0182`, sem tornar inválidas as receitas `0418|0604` com `0181`; cobrir Bradesco e Sicoob.
- O indicador monetário `8` deve ser aceito com DAC módulo 11 correto; cobrir cada adaptador.
- Uma falha em guia posterior deve continuar atômica e associada à sua `payer_reference`; cobrir pelo menos um lote de cada adaptador.

---

### Task 1: Validar FGTS nas três remessas O/W1

**Files:**
- Modify: `src/pagfor/_cnab240_fgts.py`
- Modify: `src/pagfor/bradesco.py`
- Modify: `src/pagfor/santander.py`
- Modify: `src/pagfor/sicoob.py`
- Modify: `tests/test_pagfor_bradesco.py`
- Modify: `tests/test_pagfor_santander.py`
- Modify: `tests/test_pagfor_sicoob.py`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `examples/generate_pagfor_santander.py`
- Modify: `examples/generate_pagfor_sicoob.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_payment_value_matches(field, amount, exceptional_mod11_digit=0)` de `src/pagfor/_collection_barcode.py`.
- Produces: `_fgts_collection_barcode(guide: FGTSPayment, agreement: str) -> str` em `src/pagfor/_cnab240_fgts.py`.
- Uses: cada adaptador mapeia a receita normalizada para `0181` ou `0182` e usa o código retornado na construção do `ConcessionPayment`.

- [ ] **Step 1: Escrever os testes que falham**

Em cada teste bancário, substitua a fixture sintética `846` por um gerador local
de código óptico válido que calcule DAC módulo 10 ou módulo 11 para o valor e
convênio informados. Acrescente casos parametrizados que exercitem indicador
`6` e `8`, segmento não-`5`, indicador `7`, DAC alterado, valor divergente e
convênio incompatível. Nos cenários Bradesco e Sicoob, inclua receita curta e
normalizada dos grupos `0181` e `0182`; Santander só `0181`. Afirme
`content is None`, campo `barcode` e a referência da guia inválida.

- [ ] **Step 2: Rodar os testes novos para confirmar a falha**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_bradesco.py tests/test_pagfor_santander.py tests/test_pagfor_sicoob.py`

Expected: FAIL porque os adaptadores ainda aceitam o código com segmento,
DAC, valor ou convênio incorreto.

- [ ] **Step 3: Implementar o helper e conectá-lo aos adaptadores**

Crie `_fgts_collection_barcode(guide: FGTSPayment, agreement: str) -> str`
em `_cnab240_fgts.py`. Valide primeiro os centavos de `payment_amount`, depois
os 44 dígitos, prefixo `85`, convênio informado e
`_payment_value_matches(..., exceptional_mod11_digit=0)`. Em Bradesco e
Sicoob, escolha o convênio pelo mapa `{0418, 0604} -> 0181` e
`{0327, 0337, 0345} -> 0182`; no Santander, as receitas já limitadas usam
`0181`. Reutilize o barcode retornado no `ConcessionPayment`, sem mudar O/W1.

- [ ] **Step 4: Rodar os testes focados e a suíte completa**

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_bradesco.py tests/test_pagfor_santander.py tests/test_pagfor_sicoob.py`

Expected: PASS.

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS sem regressões.

- [ ] **Step 5: Atualizar a documentação e fazer o commit**

Documente nos blocos FGTS de Bradesco, Santander e Sicoob o segmento `5`,
indicadores monetários, DAC, valor e pares receita/convênio. Preserve a
necessidade de homologação. Atualize os três exemplos CLI com códigos FGTS
válidos para que continuem executáveis. Faça um commit convencional limitado
aos arquivos da tarefa.
