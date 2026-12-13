# Bradesco GARE-SP N4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas Bradesco GARE-SP N4 para ICMS, DR e ITCMD, com o
perfil Multipag de inclusão documentado.

**Architecture:** Adicionar um serializador N4 específico ao adaptador
Bradesco e conectá-lo ao envelope tributário já existente. O modelo e o
parser de retorno já cobrem os dados; a nova lógica só especializa o writer,
o exemplo, os testes e a documentação.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-13-bradesco-gare-n4-design.md`

## Global Constraints

- Não alterar modelos, exports, Banco do Brasil, Itaú, helpers compartilhados
  ou o parser de retorno Bradesco.
- Perfil: banco `237`, arquivo `089`, lote `C/22/<22|23|24>/012`, débito
  `01`, inclusão N4 `000`, limite de 99.999 guias homogêneas.
- Mapear exclusivamente `ICMS` para `22`, `DR` para `23` e `ITCMD` para `24`,
  tanto no header do lote quanto em N4.133–134.
- Receita é quatro dígitos mais dois espaços; CPF/CNPJ válido usa `02`/`01`;
  juros ocupa N4.202–215 e multa N4.216–229; N4.230–240 são espaços.
- Rejeitar `our_number` e `receipt_messages` preenchidos, manutenção e lote
  misto. Homologação Bradesco continua obrigatória antes de produção.

## Review Focus

- Receita, juros e multa no limite devem caber nas larguras 15/14/14 sem
  inverter juros e multa; testar no teste posicional e de limites desta tarefa.
- ICMS, DR e ITCMD não podem compartilhar o lote; testar as duas ordens na
  validação de mistura desta tarefa.
- CPF e CNPJ semanticamente inválidos devem ser recusados, não apenas campos
  não numéricos; cobrir no conjunto de erros atômicos desta tarefa.
- Falha em uma guia posterior não pode devolver arquivo parcial; cobrir em
  erros e lotes mistos desta tarefa.
- O exemplo precisa produzir um N4 de 240 bytes com forma `22`; cobrir no
  teste do CLI desta tarefa.

---

### Task 1: Implementar GARE-SP N4 Bradesco, exemplo e documentação

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `GareSpPayment`, `_record`, `_digits`, `_tax_id`, `_cents`,
  `_date_field`, `_text`, `_identifier`, `valid_numeric_registration` and
  `_finish_transfer_file`.
- Produces: `BradescoPagForGenerator.generate()` aceita uma tupla exclusiva
  de `GareSpPayment` e emite um N4 por guia em `C/22/22|23|24/012`.

- [ ] Escrever testes vermelhos com um fixture `GareSpPayment` Bradesco e
  parametrizar ICMS/DR/ITCMD. Fixar arquivo `089`, header
  `23700011C22<forma>012`, débito `01`, N4 de 240 bytes e todos os offsets
  N4.18–230, inclusive receita `0462··`, CPF/CNPJ, total e juros antes de
  multa.
- [ ] Testar duas guias da mesma forma, sequências físicas, contagens dos
  trailers e soma; testar valores-limite de juros/multa, referências, CPF e
  CNPJ.
- [ ] Cobrir erros atômicos: tipo, receita, documento inválido, nome,
  referência da empresa, datas, IE, etiqueta, referência MMAAAA, parcela,
  valor/escala/estouro, `our_number` e `receipt_messages`. Cobrir manutenção
  rejeitada, mistura com todas as modalidades e mistura de formas nas duas
  ordens, além do limite lógico 99.999/100.000.
- [ ] Executar o teste vermelho:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k gare -p no:cacheprovider`
  e registrar a falha por GARE não reconhecida pelo writer Bradesco.
- [ ] Em `bradesco.py`, importar `GareSpPayment`, declarar o mapa local de
  formas e criar `_gare_sp_segment(payment: GareSpPayment, sequence: int,
  tax_code: str) -> tuple[str, int]`. Validar os campos da especificação,
  gerar `23700013/<sequência>/N000`, deixar Nosso Número vazio e emitir o
  formato N4 de 240 posições. Usar `_cents(..., integer_digits=12)` para
  juros/multa, validar total de 15 posições e gravar dez espaços finais após
  o espaço N4.230.
- [ ] Integrar o ramo em `_build`: detectar lote GARE, aplicar limite e
  homogeneidade da forma, emitir um detalhe por guia e selecionar serviço
  `22`, forma do mapa, versão `012` e débito `01`. Manter o comportamento
  existente de GPS/DARF, O, FGTS, A, J e Pix; rejeitar instrução de
  manutenção GARE como `original_payment`.
- [ ] Executar o teste verde:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py -k gare -p no:cacheprovider`.
- [ ] Adicionar `--gare-sp` ao exemplo com dados fictícios e estender o teste
  do CLI para segmento N/forma 22. Atualizar README e matriz para declarar
  escopo, formas, campos, ausência de W/manutenção/baixa e homologação.
- [ ] Executar regressão dirigida:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_bradesco.py tests\test_example_pagfor_bradesco.py tests\test_pagfor_bradesco_tax_return.py -p no:cacheprovider`.
- [ ] Executar auto-revisão, gravar relatório em `.superpowers/sdd/` com
  arquivos/testes/ressalvas e criar um commit único:
  `feat(pagfor): adiciona GARE-SP N4 Bradesco`.
