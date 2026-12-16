# BB Account Schedule Cancellation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar uma exclusão explícita de agendamento de pagamento em conta no Banco do Brasil, compatível com o escritor ACBr.

**Architecture:** Um invólucro de modelo marca a operação como manutenção BB. O escritor reutiliza o serializador A/B existente, passando o movimento `999` somente para o segmento A e mantendo os dados financeiros e físicos do pagamento original.

**Tech Stack:** Python 3.13, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-bb-account-schedule-cancellation-design.md`

## Global Constraints

- O cancelamento deve ser uma escolha explícita por `BBAccountScheduleCancellation`.
- Um lote de cancelamento aceita somente esse tipo de pagamento.
- O A recebe `999`; os demais campos, B opcional, totais e sequências permanecem iguais à inclusão equivalente.
- Pix por chave, retorno, baixa automática e homologação não fazem parte desta entrega.
- Documentação deve declarar a compatibilidade ACBr e a homologação pendente.

## Review Focus

- Um cancelamento com segmento B convencional deve manter B e sua sequência física.
- Um TED por ISPB deve manter o B e os oito dígitos do ISPB sob movimento `999` no A.
- A mistura de cancelamento BB com inclusão deve falhar sem produzir arquivo parcial.
- `cancel_scheduled=True` em `AccountPayment` simples deve continuar rejeitado.
- Valores, data, referência e trailers devem ser idênticos à inclusão, exceto pelo movimento do A.

---

### Task 1: Modelo público e escritor de cancelamento BB

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `BBAccountScheduleCancellation(original_payment: AccountPayment)` exportado por `pagfor`.
- Produces: lote BB `C/20` com A `999` e B opcional preservado.

- [ ] **Step 1: Escrever os testes que falham**

Criar testes para a construção pública, para A `999` que só difere da inclusão
na posição 15–17, para B convencional e ISPB preservados, para mistura de
tipos e para a rejeição continuada de `cancel_scheduled=True` em
`AccountPayment` simples.

- [ ] **Step 2: Executar os testes novos em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_banco_do_brasil.py -v`
Expected: FAIL porque `BBAccountScheduleCancellation` ainda não existe ou o A permanece `000`.

- [ ] **Step 3: Implementar o modelo e reutilizar o segmento A/B**

Adicionar o dataclass, o export público e o ramo exclusivo no escritor. Fazer
`_segment(payment, index, movement="000")` serializar `A` com o movimento
fornecido; o ramo de cancelamento passa `999` e valida homogeneidade do lote.

- [ ] **Step 4: Atualizar a documentação pública e a matriz**

Substituir a nota de rejeição de `AccountPayment` por instruções do invólucro,
limites e necessidade de homologação.

- [ ] **Step 5: Executar os testes focados em GREEN**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_banco_do_brasil.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-bb-account-schedule-cancellation-design.md docs/superpowers/plans/2026-12-16-bb-account-schedule-cancellation.md src/pagfor/models.py src/pagfor/__init__.py src/pagfor/banco_do_brasil.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat(pagfor): cancela agendamento em conta BB"
```

## Self-Review

- O contrato explícito, o lote exclusivo, a serialização A `999`, B opcional
  e a documentação são cobertos pela única tarefa.
- Os testes cobrem as cinco condições do Review Focus.
- Não há dependências novas ou alteração de semântica de retorno.
