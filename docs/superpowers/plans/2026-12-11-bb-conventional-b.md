# Banco do Brasil Conventional B Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar opcionalmente o segmento B convencional do Banco do Brasil para pagamentos em conta já suportados, sem alterar a remessa padrão.

**Architecture:** `AccountPayment` recebe a opção explícita e retrocompatível `bb_conventional_b`. O escritor BB concentra os campos comuns de B em um helper compartilhado com o B de TED por ISPB, trocando somente o ISPB de oito posições. A montagem de detalhes continua dirigir sequência e trailers a partir do número físico de linhas.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-bb-conventional-b-design.md`

## Global Constraints

- `bb_conventional_b` é `False` por padrão e somente `banco_do_brasil.py` o lê ou valida.
- Cobrir as formas BB já produzidas por `AccountPayment`: crédito interno `01`, TED e DOC `03`.
- O B convencional usa a inscrição existente do favorecido e os campos neutros exatos da especificação BB.
- Reproduzir o sequencial crescente gravado pelo ACBr, apesar do exemplo em branco no manual de 2019; documentar a divergência e não alegar homologação.
- Uma TED `988` continua usando seu B com ISPB; `bb_conventional_b=True` no mesmo pagamento é inválido.
- Não modelar endereço, vencimento, valores auxiliares, segmento C ou múltiplos B neste recorte.
- Nunca formar mais de 99.999 registros de detalhe físicos; o erro deve apontar o pagamento que excede o teto.

## Review Focus

- Flag omitida ou `False` deve reproduzir byte a byte a saída anterior para crédito interno, TED e DOC.
- B convencional deve ter 240 posições: CPF/CNPJ em 18–32, ISPB em branco em 233–240 e zeros/brancos nas reservas corretas.
- Ao alternar pagamentos com e sem B, a sequência de A e B e os dois trailers devem contar as linhas físicas, mas o total financeiro só uma vez por pagamento.
- TED `988` e TED convencional podem coexistir num lote `03`; só a combinação de ISPB e flag no mesmo item deve falhar sem arquivo parcial.
- O limite físico deve falhar antes de escrever uma sequência de seis caracteres e manter a referência do item inválido.

---

### Task 1: Modelo, segmento B e validação do lote

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/banco_do_brasil.py`
- Modify: `tests/test_pagfor_models.py`
- Modify: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Produces: `AccountPayment(..., bb_conventional_b: bool = False)`.
- Produces: `_conventional_b_segment(payment: AccountPayment, index: int) -> str` ou helper equivalente de B compartilhado com a TED por ISPB.
- Consumes: inscrição do `Beneficiary`, forma retornada por `_transfer`, e a lista física `details` do gerador BB.

- [x] **Step 1: Escrever testes RED do contrato e do layout B**

Adicionar uma fixture `AccountPayment` interna com `bb_conventional_b=True` e verificar A seguido de B com 240 posições: sequência ACBr, `B   `, inscrição CPF/CNPJ em 18–32, reservas e ISPB em branco. Cobrir também TED `018` e DOC `700`, e afirmar no teste de modelos que a flag padrão é `False`.

- [x] **Step 2: Executar RED do B convencional**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_banco_do_brasil.py -k conventional_b -W error`

Expected: FAIL porque o modelo não aceita a flag e o gerador não emite o B convencional.

- [x] **Step 3: Implementar `bb_conventional_b` e serialização compartilhada de B**

Adicionar o campo ao final de `AccountPayment`. Em `banco_do_brasil.py`, extrair o preenchimento neutro comum do B existente, manter o ISPB de TED `988` e usar oito espaços no B convencional. Para a flag `True`, anexar B depois de A; para `False`, não mudar o fluxo atual. Validar `type(flag) is bool` e rejeitar somente o item que combina flag e ISPB.

- [x] **Step 4: Cobrir sequência, totals e limites RED/GREEN**

Adicionar teste para lote misto A/B/A, mostrando sequências físicas e contagens dos trailers; comparação byte a byte entre flag omitida e `False`; lote `03` com TED convencional+B e TED `988`+B de ISPB; valor não booleano e item posterior flag+ISPB atômicos. Introduzir um limite físico nomeado de 99.999 e testá-lo com `monkeypatch` reduzindo o teto, para garantir diagnóstico com a referência do item que ultrapassa o limite antes de formar o registro.

- [x] **Step 5: Executar GREEN e regressão BB**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_models.py tests\\test_pagfor_banco_do_brasil.py -W error`

Expected: PASS, incluindo B existente por ISPB e todas as formas BB anteriores.

- [x] **Step 6: Commit seletivo do núcleo**

```powershell
git add src/pagfor/models.py src/pagfor/banco_do_brasil.py tests/test_pagfor_models.py tests/test_pagfor_banco_do_brasil.py
git commit -m "feat(pagfor): adiciona B convencional BB"
```

### Task 2: Documentação da opção e da homologação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/specs/2026-12-11-bb-conventional-b-design.md`
- Modify: `docs/superpowers/plans/2026-12-11-bb-conventional-b.md`

**Interfaces:**
- Documents: `AccountPayment(bb_conventional_b=True)` para BB nas formas 01/03.
- Documents: campos neutros, conflito com TED `988`, divergência de sequencial ACBr/manual e homologação pendente.

- [x] **Step 1: Atualizar documentação de uso**

No trecho BB do README, explicar que a flag é opt-in, que usa a inscrição do favorecido e não deve ser combinada com `ispb` no mesmo pagamento. Corrigir qualquer afirmação de que TED `018` não pode ter B para deixá-la condicional à flag.

- [x] **Step 2: Atualizar matriz de cobertura**

Registrar B convencional opt-in nas formas `01/03`, a preservação do B de ISPB e a divergência ACBr/manual que precisa de homologação.

- [x] **Step 3: Marcar plano e especificação executados**

Marcar os passos concluídos e registrar os hashes/testes reais, sem declarar homologação bancária.

- [x] **Step 4: Verificar documentação e commit**

Run: `git diff --check` e `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_banco_do_brasil.py -W error`

```powershell
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-11-bb-conventional-b-design.md docs/superpowers/plans/2026-12-11-bb-conventional-b.md
git commit -m "docs: documenta B convencional BB"
```

## Self-review

- O único novo dado público é a flag booleana retrocompatível da Task 1.
- A Task 1 cobre serialização, contabilização, conflito de ISPB, validação atômica e o teto de registros físicos.
- A Task 2 contém apenas contrato público e limites de homologação.
- A expansão do payload B e de outros segmentos continua explicitamente fora de escopo.

## Registro de execução

- Task 1 entregue em `916d67df086a55e1ab4d8b0b1a4a2361c429d77a`: RED com 18 falhas esperadas; GREEN com 527 testes focados e 3.261 na suíte completa, ambos com `-W error`.
- A revisão independente da Task 1 foi aprovada sem achados.
- Task 2 validada com `git diff --check` e 510 testes BB aprovados com `-W error -p no:cacheprovider`.
- A homologação bancária do B convencional permanece pendente.
