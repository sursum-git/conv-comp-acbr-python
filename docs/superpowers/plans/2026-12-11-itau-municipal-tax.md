# Itaú Municipal Tax Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar e manter remessas Itaú de IPTU, ISS e outros tributos municipais na forma `19` do SISPAG.

**Architecture:** Um `MunicipalTaxPayment` explícito seleciona o segmento O municipal sem sobrecarregar `ConcessionPayment`. Um helper privado mantém os campos compartilhados de O, mas diferencia o final legado da forma 13 dos brancos obrigatórios da forma 19. A manutenção reutiliza o serializador O existente, com serviço `22` específico da forma 19.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-itau-municipal-tax-design.md`

## Global Constraints

- Incluir somente barcode municipal `81`, de 44 ou 48 dígitos, com identificador de valor `6` ou `8`, DV e valor conciliados.
- Inclusão: arquivo ACBr `081`, lote `C/22/19/030`, O `000`, 223–230 do header e 216–240 de O em branco.
- Manutenção: forma `19`, serviço `22`, movimentos `519`/`999`, data em O.137–144 e Nosso Número em O.216–230.
- O trailer municipal segue O: quantidade de moeda zerada em 42–56 e demais reservas em branco.
- Não alterar bytes da forma `C/20/13/030`, não aceitar `7`/`9`, não implementar `517`, e não alegar homologação bancária.
- `README.md`, `docs/pagfor-cobertura.md` e `src/pagfor/__init__.py` estão modificados por trabalho compartilhado no worktree. O implementador não os edita nem os estagia; o controlador aplicará os hunks públicos no principal limpo após a revisão.

## Review Focus

- Barcode digitável de 48 posições deve ser validado, mas preservado no O sem remover os quatro DVs locais.
- Erro no segundo pagamento precisa retornar diagnóstico com `payer_reference` e nenhum arquivo parcial.
- A forma 13 precisa conservar exatamente o header, O e trailer existentes.
- Forma 19 não pode herdar serviço `20` na inclusão nem na manutenção.
- Os campos X de retorno (O.216–230 e header 223–230) precisam ser brancos, não zeros.

---

### Task 1: Inclusão municipal no segmento O

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/itau.py`
- Modify: `tests/test_pagfor_itau.py`

**Interfaces:**
- Produces: `MunicipalTaxPayment(barcode: str, taxpayer_name: str, due_date: date, payment_date: date, payment_amount: Decimal, payer_reference: str)`.
- Produces: `ItauPagForGenerator().generate()` para lote `C/22/19/030` e O municipal.
- Consumes: `_confirmed_barcode(value, paid, exceptional_mod11_digit=1)` apenas para validação e `_collection_barcode48(value)` para preservar o texto transmitido.

- [ ] **Step 1: Escrever testes RED de inclusão municipal**

Adicionar fixture de `MunicipalTaxPayment` com barcode municipal válido `816` e uma linha digitável de 48 posições. Verificar arquivo `081`, header `34100011C2219030 `, espaços em 223–230, O.18–65, contribuinte, datas, valores, referência, espaços em 216–240 e trailer O. Acrescentar teste de regressão do O da forma 13 existente.

- [ ] **Step 2: Executar RED da inclusão**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_itau.py -k municipal -W error`

Expected: FAIL porque `MunicipalTaxPayment` e a rota de forma `19` ainda não existem.

- [ ] **Step 3: Implementar o modelo e a rota O municipal**

Adicionar `MunicipalTaxPayment` a `models.py` e a `PaymentRemittance`. Em `itau.py`, extrair helper privado de O, preservar o final zero da forma 13, validar `81` com `_confirmed_barcode`, preservar entrada de 44/48 via `_collection_barcode48`, e selecionar serviço/forma `22/19`. O header atual já deixa 223–230 em branco; preservar esse comportamento e cobri-lo por teste, sem deslocar os zeros das posições 213–220.

- [ ] **Step 4: Escrever e verificar rejeições GREEN**

Cobrir segmento não municipal, `7`/`9`, DV ou valor divergente, barcode inválido, nome/data/valor inválidos e mistura com `ConcessionPayment`, sempre sem conteúdo parcial. Rodar o filtro municipal e `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_itau.py -W error`.

- [ ] **Step 5: Commit seletivo da inclusão**

Incluir somente `models.py`, `itau.py` e `tests/test_pagfor_itau.py` nesta tarefa.

### Task 2: Manutenção 519/999 da forma municipal

**Files:**
- Modify: `src/pagfor/_itau_manutencao.py`
- Modify: `tests/test_pagfor_itau_schedule.py`

**Interfaces:**
- Consumes: `ItauScheduleInstruction(payment_form="19", our_number, action, new_payment_date=None)`.
- Produces: O `999` ou `519` dentro de `C/22/19/030`, com trailer financeiro zerado.

- [ ] **Step 1: Escrever teste RED da forma 19**

Estender a tabela posicional de manutenção com forma `19`, segmento O, serviço `22`, versão `030`, data iniciando em 137, Nosso Número em 216 e total O de 33 zeros. Verificar espaços do header 223–230 e os detalhes de `999`/`519`.

- [ ] **Step 2: Executar RED da manutenção**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_itau_schedule.py -k 19 -W error`

Expected: FAIL porque a forma `19` não está em `_LAYOUTS`.

- [ ] **Step 3: Implementar seleção do serviço municipal**

Adicionar layout O da forma `19` e fazer `_schedule_details()` retornar serviço `22` para ele, preservando `20` para a forma `13`. Reutilizar a montagem existente do detalhe e do trailer.

- [ ] **Step 4: Executar GREEN e regressão da manutenção**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_itau_schedule.py -W error`

Expected: PASS, inclusive formas já cobertas.

- [ ] **Step 5: Commit seletivo da manutenção**

Incluir somente `_itau_manutencao.py` e `tests/test_pagfor_itau_schedule.py` nesta tarefa.

## Integração pública pelo controlador

Após a revisão independente dos dois commits, o controlador atualiza no principal limpo `src/pagfor/__init__.py` para exportar `MunicipalTaxPayment`, e documenta README/matriz com `C/22/19/030`, validação de barcode, manutenção `519/999`, versão ACBr `081` e homologação pendente. Esses arquivos não são editados nesta branch porque já têm mudanças compartilhadas não relacionadas.

## Self-review

- A inclusão, validação, layout O, headers/trailers e preservação da forma 13 pertencem à Task 1.
- Os dois movimentos suportados e o serviço correto da manutenção pertencem à Task 2.
- A exposição pública e a documentação ficam explicitamente isoladas para o principal limpo, sem risco de absorver mudanças concorrentes.
