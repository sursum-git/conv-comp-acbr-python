# Itaú GNRE Remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (\`- [ ]\`) syntax for tracking.

**Goal:** Gerar e manter remessas Itaú SISPAG de GNRE e tributos estaduais com código de barras na forma \`91\`.

**Architecture:** Um \`GnrePayment\` explícito transporta os dados GNRE que o O precisa e os metadados necessários à regra SP/receita. A validação de linha digitável passa a ser compartilhada com o IPTU/ISS; o gerador reutiliza o segmento O e a manutenção existente, selecionando serviço \`22\` e trailer O de 15 posições.

**Tech Stack:** Python 3.13, dataclasses, Decimal e pytest.

**Spec:** \`docs/superpowers/specs/2026-12-15-itau-gnre-remittance-design.md\`

## Global Constraints

- Não adicionar dependências externas.
- Preservar os bytes de todas as remessas Itaú sem \`GnrePayment\`.
- Inclusão GNRE: arquivo \`081\`, lote \`C/22/91/030\`, segmento O e trailer O de 15 zeros em 42–56.
- O número de nota fiscal em O.163–171 é obrigatório somente para GNRE-SP de receita \`10009.9\`/\`100099\`; nos demais casos sai zerado.
- Validar somente códigos de arrecadação monetários de 44/48 posições, indicadores \`6\`/\`8\`, DVs e valor compatível.
- Manutenção \`91\` deve usar O, serviço \`22\` e os movimentos \`517\`, \`519\` e \`999\` já expostos por \`ItauScheduleInstruction\`.
- Não alegar homologação bancária nem habilitar baixa automática do retorno GNRE.

## Review Focus

- A linha digitável de 48 posições com indicador \`8\` deve validar os quatro DVs locais e ainda ser transmitida inteira.
- A regra SP/\`10009.9\` deve aceitar a grafia fiscal pontuada e seis dígitos, sem liberar uma nota em qualquer outra receita.
- O trailer \`91\` precisa ter 15, não 18, posições numéricas após o total financeiro.
- Um segundo GNRE inválido não pode produzir conteúdo parcial e deve preservar sua referência no diagnóstico.
- \`517\`, \`519\` e \`999\` da forma \`91\` devem continuar usando O e serviço \`22\`, sem mudar as formas \`13\` e \`19\`.

---

### Task 1: Modelo GNRE e inclusão no segmento O

**Files:**
- Modify: \`src/pagfor/models.py\`
- Modify: \`src/pagfor/__init__.py\`
- Modify: \`src/pagfor/_itau_collection.py\`
- Modify: \`src/pagfor/itau.py\`
- Modify: \`tests/test_pagfor_itau.py\`

**Interfaces:**
- Produces: \`GnrePayment(barcode: str, taxpayer_name: str, due_date: date, payment_date: date, payment_amount: Decimal, payer_reference: str, state: str, revenue_code: str, invoice_number: str = "")\`.
- Produces: \`ItauPagForGenerator().generate()\` para \`C/22/91/030\` e O de 240 posições.
- Consumes: \`_confirmed_barcode(value, paid, exceptional_mod11_digit=1)\` para validar 44/48 posições sem alterar a representação transmitida.

- [ ] **Step 1: Escrever testes RED de GNRE**

Adicionar fixture pública de \`GnrePayment\` e testes literais para: O SP/\`10009.9\` com NF em 163–171; GNRE não-SP sem nota; barcode óptico e linha digitável; header \`34100011C2291030\`; trailer com 15 zeros. Nomear no comentário de cada teste a alteração de produção que ele detecta.

- [ ] **Step 2: Executar RED da inclusão**

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_pagfor_itau.py -k gnre -q\`

Expected: FAIL porque \`GnrePayment\` e a forma \`91\` não existem.

- [ ] **Step 3: Implementar o modelo, validação e rota GNRE**

Adicionar o dataclass e a exportação pública. Normalizar a validação de 48 posições em \`_itau_collection\` para os identificadores \`6\` e \`8\`; manter a entrada original no segmento O. Em \`itau.py\`, tornar o serializador O capaz de receber a NF e o final da forma, criar \`_gnre()\`, selecionar forma \`91\`, serviço \`22\` e 15 zeros no trailer. Não modificar a saída existente das formas 13/19.

- [ ] **Step 4: Executar GREEN e rejeições**

Adicionar casos para UF/receita/NF inválidas, barcode, valor, nome, referência e data inválidos, e mistura com \`MunicipalTaxPayment\`/\`ConcessionPayment\`, confirmando ausência de arquivo parcial. Rodar:

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_pagfor_itau.py -q\`

Expected: PASS.

- [ ] **Step 5: Commit**

\`\`\`bash
git add src/pagfor/models.py src/pagfor/__init__.py src/pagfor/_itau_collection.py src/pagfor/itau.py tests/test_pagfor_itau.py
git commit -m "feat(pagfor): adiciona GNRE do Itau"
\`\`\`

### Task 2: Manutenção SISPAG da forma 91

**Files:**
- Modify: \`src/pagfor/_itau_manutencao.py\`
- Modify: \`tests/test_pagfor_itau_schedule.py\`

**Interfaces:**
- Consumes: \`ItauScheduleInstruction(payment_form="91", our_number, action, new_payment_date=None, new_payment_amount=None)\`.
- Produces: O \`517\`, \`519\` ou \`999\` em \`C/22/91/030\`, com total financeiro e quantidade de moeda zerados.

- [ ] **Step 1: Escrever testes RED da manutenção**

Incluir forma \`91\` nas tabelas posicionais de \`517\`/\`519\`/\`999\`, esperando segmento O, serviço \`22\`, versão \`030\`, data em 137, valor em 122, Nosso Número em 216 e 33 zeros no trailer de manutenção.

- [ ] **Step 2: Executar RED da manutenção**

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_pagfor_itau_schedule.py -k 91 -q\`

Expected: FAIL porque a forma \`91\` ainda não está em \`_LAYOUTS\`.

- [ ] **Step 3: Implementar seleção 91**

Adicionar \`"91": _COLLECTION\` e classificar 91 como serviço \`22\`; não duplicar o serializador O.

- [ ] **Step 4: Executar GREEN**

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_pagfor_itau_schedule.py -q\`

Expected: PASS.

- [ ] **Step 5: Commit**

\`\`\`bash
git add src/pagfor/_itau_manutencao.py tests/test_pagfor_itau_schedule.py
git commit -m "feat(pagfor): mantem GNRE do Itau"
\`\`\`

### Task 3: Exemplo e documentação pública

**Files:**
- Modify: \`examples/generate_pagfor_itau.py\`
- Modify: \`tests/test_example_pagfor_itau.py\`
- Modify: \`README.md\`
- Modify: \`docs/pagfor-cobertura.md\`

**Interfaces:**
- Consumes: a API pública \`GnrePayment\` e \`ItauPagForGenerator\`.
- Produces: opção executável \`--gnre\` e documentação de forma, NF, trailer e homologação.

- [ ] **Step 1: Escrever teste RED do exemplo**

Acrescentar \`--gnre\` à matriz do exemplo e esperar forma \`91030\`, serviço \`22\`, um segmento O e cinco linhas CNAB.

- [ ] **Step 2: Executar RED do exemplo**

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_example_pagfor_itau.py -k gnre -q\`

Expected: FAIL porque a opção não existe.

- [ ] **Step 3: Implementar exemplo e documentação**

Adicionar \`--gnre\` com dados fictícios válidos. Documentar \`GnrePayment\`, a regra SP/\`10009.9\`, posição da NF, forma \`C/22/91/030\`, trailer de 15 zeros, manutenção disponível, divergência legada do ACBr e a necessidade de homologação.

- [ ] **Step 4: Executar GREEN focado**

Run: \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests\\test_example_pagfor_itau.py tests\\test_pagfor_itau.py tests\\test_pagfor_itau_schedule.py -q\`

Expected: PASS.

- [ ] **Step 5: Commit**

\`\`\`bash
git add examples/generate_pagfor_itau.py tests/test_example_pagfor_itau.py README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta GNRE do Itau"
\`\`\`

## Self-review

- Task 1 cobre API, formato, validação, NF e isolamento de tipos.
- Task 2 cobre todos os movimentos de manutenção aceitos pelo modelo existente.
- Task 3 torna a API utilizável, visível e honesta quanto à homologação.
- O único detalhe que diverge da fonte ACBr legada — trailer de 15 posições — está explícito na especificação e coberto por teste literal.

## Final verification and review

1. Executar \`C:\\Python313\\python.exe -m pytest -p no:cacheprovider\` na branch inteira.
2. Solicitar revisão independente com atenção ao trailer, à NF SP e aos DVs de linha digitável.
3. Corrigir achados Critical ou Important com RED→GREEN; registrar Minor como pendência.
4. Integrar em \`master\`, repetir a suíte completa no principal, fazer push e confirmar \`origin/master\` no commit integrado.

