# Folha de Pagamento Santander Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar uma folha Santander exclusiva em `033/060/C/30/01|05/031`, com A+B obrigatório por empregado.

**Architecture:** Adicionar uma rota dedicada ao adaptador Santander, mantendo
o caminho de fornecedores inalterado. A rota monta A e B de folha a partir de
`AccountPayment`, reutiliza validações de conta e os trailers CNAB de um lote,
mas não reaproveita o B convencional incompatível do fornecedor.

**Tech Stack:** Python, dataclasses, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-20-santander-payroll-design.md`

## Global Constraints

- Expor somente `SantanderPagForGenerator.generate_payroll(remittance)`.
- Aceitar `AccountPayment` interno Santander, CPF, câmara `000` e conta
  corrente (`None`/`01`) ou poupança (`03`).
- Emitir `060/C/30/01|05/031`, A+B por empregado e header com densidade
  `00000`.
- B deve usar CPF, data de pagamento em B.128--135, valor do documento igual
  a A, histórico `00000` e ocorrências em branco.
- Preservar fornecedores, Pix, conta de pagamento, OP e demais serviços.
- Não implementar retorno, manutenção, cancelamento, multilote ou alegar
  homologação.
- Executar pytest com `-p no:cacheprovider`.

## Review Focus

- Conta externa, TED, DOC, Pix, ISPB ou conta de pagamento não pode cair em
  C/30.
- Um CNPJ de empregado deve falhar, mesmo que o B convencional aceite CNPJ.
- As formas `01` e `05` não podem coexistir no mesmo lote salarial.
- O A deve gravar `00` em 218--219 e o B deve deixar 231--240 em branco.
- O header de folha deve usar `06000000`, não o `06001600` de fornecedores.

---

### Task 1: Contrato posicional e validações vermelhas

**Files:**
- Modify: `tests/test_pagfor_santander.py`

**Interfaces:**
- Consumes: `SantanderPagForGenerator` e `AccountPayment` existentes.
- Produces: expectativas independentes para
  `generate_payroll(remittance) -> GenerationResult`.

- [x] **Step 1: Escrever testes posicionais de folha**

Cobrir `C/30/01/031`, `C/30/05/031`, A+B físico, header `06000000`, CPF no
B, valor de documento igual ao pagamento, trailers e CNPJ alfanumérico da
empresa.

- [x] **Step 2: Escrever testes de isolamento e entradas inválidas**

Cobrir CPF inválido/CNPJ de empregado, banco externo, câmara não `000`,
TED/DOC, ISPB, conta de pagamento, `payment_account_number`, complemento B
convencional e mistura `01`/`05`, sempre sem conteúdo parcial.

- [x] **Step 3: Rodar o recorte vermelho**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_santander.py -q`

Expected: FAIL porque `generate_payroll` ainda não existe. Confirmado: 16
falhas de `AttributeError`; as 256 verificações Santander preexistentes
continuam aprovadas.

### Task 2: Serializador salarial dedicado

**Files:**
- Modify: `src/pagfor/santander.py`
- Test: `tests/test_pagfor_santander.py`

**Interfaces:**
- Consumes: os testes e o contrato da Task 1.
- Produces: `SantanderPagForGenerator.generate_payroll(remittance)`.

- [x] **Step 1: Implementar helpers privados de empresa, A e B salarial**

Criar somente os helpers necessários para a inscrição de empresa atual,
seleção `01`/`05`, A com finalidade `00` e B obrigatório conforme a spec.
Usar `valid_numeric_registration` para o CPF do empregado e repetir os
centavos em B.136--150.

- [x] **Step 2: Implementar `_build_payroll` e a API pública**

Validar lote exclusivo, limitar a 49.999 empregados, anexar referências aos
diagnósticos e finalizar com o trailer CNAB de um lote. `generate()` e
`generate_batches()` permanecem sem alteração semântica.

- [x] **Step 3: Rodar o recorte verde**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_santander.py -q`

Expected: PASS. Confirmado: 284 testes Santander e do exemplo aprovados.

### Task 3: Exemplo, documentação e publicação

**Files:**
- Modify: `examples/generate_pagfor_santander.py`
- Modify: `tests/test_example_pagfor_santander.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-20-santander-payroll.md`

**Interfaces:**
- Consumes: `generate_payroll(remittance)` da Task 2.
- Produces: exemplo executável e limites operacionais documentados.

- [x] **Step 1: Escrever testes vermelhos para `--folha`**

Executar o exemplo em subprocesso, exigir lote `C/30/01/031`, A+B e seis
registros físicos de 240 posições.

- [x] **Step 2: Implementar o exemplo e documentar o contrato**

Adicionar `--folha` como modo exclusivo. Documentar formas `01`/`05`, CPF,
B obrigatório, ausência de retorno/manutenção/multilote e homologação.

- [x] **Step 3: Rodar regressão, revisar e publicar**

Run: `python -m pytest -p no:cacheprovider`

Expected: PASS em toda a suíte; revisar independentemente, integrar em
`master`, testar o recorte Santander no `master`, fazer push e confirmar o
remoto. A suíte isolada e o exemplo aprovaram 284 testes, a regressão completa
aprovou 5.428; a revisão independente não encontrou bloqueador.

## Self-review

Cada requisito da spec pertence à Task 1 ou 2; Task 3 só expõe e documenta a
API concluída. Não há sobreposição com o C/20 atual: o método público de
folha é o limite explícito que impede reinterpretar pagamentos de
fornecedor.
