# Ailos DDA por título Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** permitir selecionar o vínculo DDA/J53 individualmente em cada boleto da remessa Ailos.

**Architecture:** O modelo compartilhado recebe um indicador semântico
`dda_linked`. O serializador CECRED calcula a quantidade física de J53
antes de escrever linhas e decide o complemento por boleto, preservando o
argumento legado `dda=True` como seleção global. Documentação e exemplo
passam a preferir o indicador individual.

**Tech Stack:** Python 3, dataclasses, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-14-ailos-per-title-dda-design.md`

## Global Constraints

- Acrescentar `BoletoPayment.dda_linked: bool = False` após
  `sacador_avalista`.
- O adaptador CECRED interpreta a seleção efetiva como
  `dda or payment.dda_linked`; outros adaptadores permanecem inalterados.
- `dda=True` preserva a compatibilidade byte a byte e exige lote de
  boletos como hoje.
- Validar `dda` e `dda_linked` como booleanos estritos; erro individual
  usa `invalid_field`, `dda_linked` e `payer_reference`.
- Gerar no máximo 99.999 detalhes físicos:
  `2 * quantidade_de_boletos + quantidade_de_J53`.
- J53 fica após J52, usa empresa como pagador final e `payment.payer`
  como agregador; total financeiro não duplica o boleto.
- Não ampliar o escopo para Pix, captura/retorno DDA, segmento O ou outros
  bancos; documentar que o lote misto requer homologação Ailos.

## Review Focus

- `dda=True` com `dda_linked=True` não pode duplicar J53; cobrir na
  Tarefa 1.
- Valor não booleano em título posterior deve rejeitar o lote inteiro mesmo
  com `dda=True`; cobrir na Tarefa 1.
- 49.999 títulos com o único vínculo no último título devem chegar ao
  sequencial 99.999 e aceitar; dois vínculos devem rejeitar o limite físico;
  cobrir na Tarefa 1.
- Títulos alternados vinculados e não vinculados, e lotes mistos com flag
  válido, devem manter os erros existentes, sequenciais, trailers e total
  financeiro corretos; cobrir na Tarefa 1.
- O exemplo deve demonstrar títulos vinculados e não vinculados no mesmo
  lote e preservar as saídas dos modos existentes. A documentação deve
  registrar a compatibilidade do argumento legado `dda=True`.

---

### Task 1: modelo e serialização seletiva

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/cecred.py`
- Modify: `tests/test_pagfor_cecred.py`

**Interfaces:**
- Consumes: `BoletoPayment`, `CecredPagForGenerator.generate(remittance, *, dda=False)`.
- Produces: `BoletoPayment.dda_linked: bool` e J53 seletivo no gerador
  CECRED.

- [x] **Step 1: Escrever os testes que falham**

Adicionar testes para três boletos alternados, equivalência do modo legado,
flag inválida atômica e os dois limites físicos. Para o limite aceito,
marcar somente o último dos 49.999 títulos e conferir sequencial 99.999,
trailer de lote 100.001 e de arquivo 100.003. Verificar J53 em
`J → J52 → J53`, pagador final/agregador, sequências, trailers, valor e
que a pré-validação não substitui os erros existentes de lote misto.

- [x] **Step 2: Executar os testes novos para confirmar RED**

Run: `C:\\anaconda3\\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cecred.py`

Expected: FAIL porque `BoletoPayment` ainda não aceita `dda_linked`.

- [x] **Step 3: Implementar o contrato**

Adicionar o campo ao final da dataclass. No CECRED, validar os flags antes
da serialização, calcular o orçamento físico, e fazer `_boleto` acrescentar
um único J53 quando a seleção efetiva for verdadeira.

- [x] **Step 4: Executar os testes CECRED**

Run: `C:\\anaconda3\\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_cecred.py tests/test_example_pagfor_cecred.py`

Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add src/pagfor/models.py src/pagfor/cecred.py tests/test_pagfor_cecred.py
git commit -m "feat(pagfor): permite DDA por boleto na Ailos"
```

### Task 2: exemplo e documentação pública

**Files:**
- Modify: `examples/generate_pagfor_cecred.py`
- Modify: `tests/test_example_pagfor_cecred.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Create: `docs/superpowers/specs/2026-12-14-ailos-per-title-dda-design.md`
- Create: `docs/superpowers/plans/2026-12-14-ailos-per-title-dda.md`

**Interfaces:**
- Consumes: `BoletoPayment.dda_linked` da Tarefa 1.
- Produces: exemplo e documentação que recomendam seleção por boleto e
  deixam explícita a compatibilidade de `dda=True`.

- [x] **Step 1: Atualizar o teste do exemplo**

Adicionar `--dda-misto` ao teste para exigir dois boletos: o primeiro com
J53 e o segundo somente com J/J52. Manter os formatos e os arquivos já
publicados.

- [x] **Step 2: Executar o teste para confirmar RED**

Run: `C:\\anaconda3\\python.exe -m pytest -q -p no:cacheprovider tests/test_example_pagfor_cecred.py`

Expected: FAIL porque `--dda-misto` ainda não existe.

- [x] **Step 3: Atualizar exemplo e documentação**

No exemplo, preencher `dda_linked=True` nos títulos vinculados e chamar o
gerador sem o argumento global. Adicionar `--dda-misto` para mostrar os
dois títulos no mesmo lote. Explicar no README e na matriz que o campo
permite lote misto, que `dda=True` continua selecionando todos os títulos
e que a homologação Ailos segue obrigatória. Registrar o teto de 99.999
detalhes físicos.

Run: `C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_example_pagfor_cecred.py tests/test_pagfor_cecred.py`

Expected: PASS.

- [x] **Step 4: Executar a suíte completa**

Run: `C:\\anaconda3\\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add examples/generate_pagfor_cecred.py tests/test_example_pagfor_cecred.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-14-ailos-per-title-dda-design.md docs/superpowers/plans/2026-12-14-ailos-per-title-dda.md
git commit -m "docs(pagfor): documenta DDA por boleto na Ailos"
```

## Self-review

- Cada requisito do design é coberto pela Tarefa 1 ou 2.
- O nome, tipo e posição de `dda_linked` são iguais no design, nos testes,
  no gerador e no exemplo.
- Os cinco riscos da revisão possuem teste indicado.
- O plano separa a alteração de comportamento da atualização pública e não
  inclui alterações não relacionadas.
