# Caixa FGTS O + W1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar e ler conservadoramente remessas Caixa FGTS 0181 em pares
O+W1, com perfil `080/C/22/11/041`.

**Architecture:** Criar serializador W1 local em `caixa.py`, reutilizando O,
headers e trailers já existentes. Estender apenas o leitor Caixa de
arrecadação para aceitar W como complemento bruto, sempre sem baixa
automática; não tocar no helper W compartilhado nem em outros bancos.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-13-caixa-fgts-o-w1-design.md`

## Global Constraints

- Não alterar `FGTSPayment`, exports, helpers compartilhados ou adaptadores
  de outros bancos.
- Perfil obrigatório: `104`, arquivo `080`, lote `C/22/11/041`, compromisso
  `01`, O+W1 físico, sem indicador de débito artificial.
- Aceitar somente o segmento FGTS `5` com arrecadador `0181` no barcode e
  receitas normalizadas `0418` ou `0604`; rejeitar `0182`, `0327`, `0337` e
  `0345`.
- W1 Caixa é `W19`, grava `01` em 177–178, seis espaços em 179–184, CNPJ
  `1 ` ou CEI `4 `, contribuinte à esquerda e lacre/DV opcionais.
- Validar os dois DVs módulo 11 do identificador FGTS de 16 dígitos.
- Lote exclusivo, máximo 49.999 guias, dois detalhes por guia e apenas O no
  total. Cancelamento e baixa automática FGTS ficam fora do escopo.
- Homologação Caixa do convênio, campos de contribuinte e retorno real é
  obrigatória antes de produção.

## Review Focus

- W.11.1 deve ter seis espaços, nunca receita; testar ambas as receitas e
  todos os offsets W relevantes nesta tarefa.
- O tipo contribuinte Caixa é `1 ` / `4 ` e o CEI é preenchido à direita;
  testar CNPJ, CEI e ambos vazios nesta tarefa.
- Identificador FGTS deve rejeitar DVs alterados, não apenas tamanho; testar
  DV1 e DV2 nesta tarefa.
- O W no retorno deve ser preservado e impedir baixa, sem quebrar O/Z já
  existente; testar O/W/Z e regressão O/Z nesta tarefa.
- Mistura ou guia inválida posterior não pode gerar arquivo parcial; testar
  as duas ordens e o limite lógico nesta tarefa.

---

### Task 1: Implementar FGTS Caixa O+W1, retorno, exemplo e documentação

**Files:**
- Modify: `src/pagfor/caixa.py`
- Modify: `src/pagfor/caixa_concession_return.py`
- Modify: `tests/test_pagfor_caixa.py`
- Modify: `tests/test_pagfor_caixa_concession_return.py`
- Modify: `examples/generate_pagfor_caixa.py`
- Modify: `tests/test_example_pagfor_caixa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `FGTSPayment`, `ConcessionPayment`, `_concession_segment`,
  `_finish_transfer_file`, `_payment_value_matches` and `_physical_groups`.
- Produces: `CaixaPagForGenerator.generate()` aceita lote exclusivo de
  `FGTSPayment` e `parse_caixa_concession_return()` aceita O/W/Z,
  expondo `raw_w_complements` e mantendo a guia para conferência.

- [ ] Escrever testes vermelhos com guias 0418/CNPJ e 0604/CEI usando
  barcode 0181 válido. Fixar `10400011C2211041`, O/W/O/W nas sequências
  1–4, W19, seis espaços em W.179–184, tipo/inscrição, identificador,
  lacres, trailers físicos e soma financeira só dos O.
- [ ] Cobrir contribuinte vazio, receita normalizada/recusada, barcode 44 vs
  48, segmento FGTS 5, arrecadador 0181/0182, DAC/valor, referência, datas, valor, Nosso
  Número, DVs FGTS, lacres, atomicidade, mistura nas duas ordens, 49.999/50.000
  e cancelamento recusado.
- [ ] Estender testes de retorno: O/W/Z válido é aceito, W fica em
  `raw_w_complements`, `is_settled` é falso; O/Z pré-existente mantém o
  comportamento. Remover apenas a expectativa incompatível de que W sempre
  cause erro de envelope.
- [ ] Executar testes vermelhos:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py -k fgts -p no:cacheprovider`.
- [ ] Em `caixa.py`, importar `FGTSPayment` e criar helpers locais para
  barcode FGTS 5/0181/valor, identificador FGTS/DVs, contribuinte CNPJ/CEI/vazio,
  texto opcional e `_caixa_fgts_w1_segment`. Reusar O por
  `_concession_segment`; integrar lote exclusivo, sequência física, limite e
  total sem modificar W compartilhado, modelos ou outros bancos.
- [ ] Em `caixa_concession_return.py`, aceitar grupos `OWZ` com W repetível,
  localizar Z por segmento, expor `raw_w_complements: tuple[str, ...] = ()`
  ao fim da dataclass e exigir ausência de W para `is_settled=True`.
- [ ] Executar testes verdes:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py -k fgts -p no:cacheprovider`.
- [ ] Adicionar `--fgts` ao exemplo e seu teste. Atualizar README e matriz
  com 0181/0418/0604, W local, retorno para conferência, ausência de
  cancelamento e homologação.
- [ ] Executar regressão dirigida:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_example_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py tests\test_pagfor_bradesco.py tests\test_pagfor_santander.py tests\test_pagfor_sicoob.py -p no:cacheprovider`.
- [ ] Executar auto-revisão, gravar relatório em `.superpowers/sdd/` com
  arquivos/testes/ressalvas e criar um commit único:
  `feat(pagfor): adiciona FGTS O W1 Caixa`.
