# Santander FGTS O + W1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas FGTS Santander CNAB 240 com pares O+W1 conforme o
manual V11.7, preservando os perfis bancários existentes.

**Architecture:** Parametrizar o escritor W1 comum com valores Santander sem
alterar o padrão Bradesco. Adicionar um ramo exclusivo de `FGTSPayment` no
gerador Santander, reutilizando o escritor O de arrecadação.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-12-santander-fgts-o-w1-design.md`

## Global Constraints

- Não mudar modelos, exportações, retorno Santander, Itaú ou Bradesco além da
  extensão retrocompatível do helper W1.
- Perfil regular Santander `ConcessionPayment` permanece `030`; somente FGTS
  novo usa `010`.
- Receitas Santander: apenas `0418`/`0604`; homologação bancária obrigatória.
- Trabalhar em TDD: escrever o teste que falha antes do código correspondente.

## Review Focus

- Campos W1 Santander: receita `000000`, CNPJ `02`, CEI `04`, sequências e
  offsets exatos.
- Nenhuma regressão byte a byte no W1 padrão Bradesco ou em O Santander comum.
- Total financeiro e contadores físicos corretos.

---

### Task 1: Implementar FGTS Santander, exemplo e documentação

**Files:**
- Modify: `src/pagfor/_cnab240_fgts.py`
- Modify: `src/pagfor/santander.py`
- Modify: `tests/test_pagfor_santander.py`
- Modify: `examples/generate_pagfor_santander.py`
- Modify: `tests/test_example_pagfor_santander.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

- [ ] Escrever testes Santander FGTS para duas guias (`418` CNPJ e `0604`
  CEI), validando `O/W1/O/W1`, sequências 1–4, lote
  `03300011C2211010 `, trailers, total financeiro único e offsets W1.
  Confirmar W1 com `000000`, CNPJ `02` e CEI `04` preenchido em 14 posições.
- [ ] Cobrir normalização das receitas (`0418`/`604`), rejeição das demais
  inclusive `327`/`337`/`345`, `our_number`, campos obrigatórios, atomicidade,
  lote misto, instruções de manutenção e limite de 49.999 guias.
- [ ] Adicionar regressão explícita de que o helper sem novos argumentos ainda
  escreve Bradesco com receita `0418  ` e CNPJ `01`.
- [ ] Executar e registrar o teste vermelho:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander.py -k fgts -p no:cacheprovider`
- [ ] Acrescentar argumentos opcionais validados a `_fgts_w1_segment`; o
  comportamento sem argumentos deve permanecer idêntico.
- [ ] Criar o ramo exclusivo Santander: receitas permitidas, O compartilhado,
  W1 parametrizado, `our_number` vazio, serviço 22, forma 11, versão 010 e
  limite de 49.999.
- [ ] Executar a suíte Santander até ficar verde:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander.py -p no:cacheprovider`
- [ ] Adicionar `--fgts` ao exemplo, seu teste de CLI e documentação de
  capacidade/limites/homologação no README e na matriz.
- [ ] Rodar a regressão cruzada:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_santander.py tests\test_example_pagfor_santander.py tests\test_pagfor_bradesco.py tests\test_pagfor_itau_tributos.py -p no:cacheprovider`
- [ ] Fazer auto-revisão de escopo e reportar arquivos alterados, testes e
  quaisquer ressalvas de homologação. Não criar commit; o integrador revisará
  antes de integrar.
