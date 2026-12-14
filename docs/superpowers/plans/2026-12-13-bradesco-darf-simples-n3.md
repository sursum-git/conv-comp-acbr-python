# Bradesco DARF Simples N3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas Bradesco de DARF Simples N3 no perfil Multipag
atual, com período de apuração em `DDMMAAAA`.

**Architecture:** Acrescentar um adaptador local mínimo para validar e
envelopar o payload N3 já gerado pelo helper federal compartilhado. O ramo
Bradesco seleciona um lote tributário exclusivo `C/22/18/012`; modelo,
serializador N3 genérico e parser de retorno permanecem inalterados.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-13-bradesco-darf-simples-n3-design.md`

## Global Constraints

- Não alterar modelos, exports, Banco do Brasil, outros adaptadores, helpers
  federais compartilhados ou o parser de retorno Bradesco.
- Perfil obrigatório: banco `237`, arquivo `089`, lote `C/22/18/012`, débito
  `01`, inclusão `N000`, receita `6106` seguida de dois espaços e máximo de
  99.999 guias homogêneas.
- N3.135–142 é `DarfSimplesPayment.period` em `DDMMAAAA`, não `MMAAAA`.
- CPF/CNPJ deve ser semanticamente válido e gravar `02`/`01`; Nosso Número
  vazio, `due_date=None`, sem manutenção, W ou baixa automática N3.
- Homologação do convênio Bradesco e de arquivo N3 aceito é obrigatória antes
  de uso em produção.

## Review Focus

- A decisão crítica é ocupar oito bytes do período; testar explicitamente
  N3.135–142 e preservar os offsets seguintes nesta tarefa.
- O perfil não pode herdar o envelope N-only `040` do ACBr; testar arquivo
  `089`, lote `C/22/18/012` e débito `01` nesta tarefa.
- A guia inválida posterior não pode devolver conteúdo parcial; testar
  atomicidade e misturas nas duas ordens nesta tarefa.
- CPF/CNPJ deve ter dígito verificador válido, não apenas tamanho numérico;
  cobrir no conjunto de erros atômicos desta tarefa.
- A manutenção N3 continua indisponível depois da inclusão; preservar o
  diagnóstico existente em teste desta tarefa.

---

### Task 1: Implementar DARF Simples N3 Bradesco, exemplo e documentação

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `DarfSimplesPayment`, `_federal_tax_segment`, `_tax_id`,
  `_identifier`, `valid_numeric_registration` and `_finish_transfer_file`.
- Produces: `BradescoPagForGenerator.generate()` aceita uma tupla exclusiva
  de `DarfSimplesPayment` e emite um N3 por guia em `C/22/18/012`.

- [ ] Escrever testes vermelhos que substituam a rejeição de N3. Fixar
  cabeçalho/lote/débito, N3 de 240 bytes, receita `6106··`, CPF e CNPJ,
  período N3.135–142 em `DDMMAAAA`, receita bruta, percentual, principal,
  multa, juros, total e trailers.
- [ ] Cobrir duas guias, sequências e soma; valores nos limites de 15/7/15,
  escala decimal, CPF/CNPJ inválidos, campos obrigatórios, `our_number`,
  `due_date`, estouro e falha atômica em guia posterior.
- [ ] Cobrir lote exclusivo contra GPS, DARF, GARE, DARF Simples em posição
  inversa e todas as modalidades existentes; testar 99.999/100.000 e manter
  manutenção N3 rejeitada como `original_payment`.
- [ ] Executar o teste vermelho:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k simples -p no:cacheprovider`
  e registrar a falha por N3 ainda bloqueado.
- [ ] Em `bradesco.py`, criar `_darf_simples_segment(payment:
  DarfSimplesPayment, sequence: int) -> tuple[str, int, str]`. Validar
  documento, Nosso Número e vencimento; chamar `_federal_tax_segment` com
  banco `237`, receita `6106  `, referência de 20 posições, Nosso Número com
  20 espaços e dez espaços de ocorrência. Integrar como lote tributário
  homogêneo de forma `18`, preservando GPS/DARF/N4/O/FGTS/A/J/Pix e mantendo
  manutenção N3 indisponível.
- [ ] Executar o teste verde:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k simples -p no:cacheprovider`.
- [ ] Adicionar `--darf-simples` ao exemplo e ao teste CLI. Atualizar README
  e matriz de cobertura com perfil, período de oito posições, escopo de
  inclusão e homologação obrigatória.
- [ ] Executar regressão dirigida:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py tests\test_example_pagfor_bradesco.py tests\test_pagfor_bradesco_tax_return.py -p no:cacheprovider`.
- [ ] Executar auto-revisão, gravar relatório em `.superpowers/sdd/` com
  arquivos/testes/ressalvas e criar um commit único:
  `feat(pagfor): adiciona DARF Simples N3 Bradesco`.
