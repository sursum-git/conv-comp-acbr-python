# Sicredi Current Order Payment Remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessa atual de Ordem de Pagamento Sicredi `089/045` sem alterar os perfis legados.

**Architecture:** Uma base privada reaproveitável concentrará a validação de empresa do perfil atual Sicredi. Um writer OP privado reutilizará modelos, A/B e trailers CNAB-240, mas limitará o novo perfil a `AccountPayment(transfer_method="OP")` e aos offsets atuais do manual.

**Tech Stack:** Python 3.13, dataclasses imutáveis, pytest e CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-16-sicredi-order-payment-remittance-design.md`

## Global Constraints

- `account_layout="legacy_082_042"` continua padrão e byte a byte compatível.
- `account_layout="current_089_045"` aceita somente OP homogênea `AccountPayment` no envelope `748/089/C/20/10/045`.
- A OP exige câmara `000`, sem `transfer_code` ou `ispb`, referência identificável e alinhada de 1--20, banco/agência/conta não-zerados, valor positivo de até R$ 10.000,00 e até 10.000 itens.
- O novo perfil usa A+B, trailer com 18 zeros e sem campos de finalidade TED/DOC.
- Não ampliar retorno, cancelamento, manutenção, baixa nem alegar homologação bancária.

## Review Focus

- O novo caminho não pode aceitar `OP` no perfil legado nem modificar qualquer byte legado; testar default e opt-in legado contra a mesma remessa.
- A referência OP deve ocupar todas as 20 posições 74--93, sem truncar o 17º--20º caractere; testar literal de 20 posições.
- O lote atual deve usar `089/045`, câmara `000`, A+B físicos, tail do header em branco e 18 zeros no trailer; testar offsets literais.
- Valores de R$ 10.000,00 e 10.000 OPs são limites inclusivos; testar a borda superior e a primeira rejeição acima.
- TED/DOC/Pix/concessionária, câmara errada, `transfer_code`, `ispb` e perfil desconhecido devem falhar atomicamente; testar cada classe de entrada.

---

### Task 1: Writer OP atual e API explícita

**Files:**
- Modify: `src/pagfor/sicredi.py`
- Modify: `tests/test_pagfor_sicredi.py`

**Interfaces:**
- Consumes: `SicrediPagForGenerator.generate(remittance, *, dda=False, historical_taxes=False, concession_layout="legacy_082_042")` e `AccountPayment`.
- Produces: `SicrediPagForGenerator.generate(..., account_layout="current_089_045") -> GenerationResult` para um lote OP A+B.

- [x] **Step 1: Escrever os testes vermelhos do perfil OP atual**

Criar fixtures literais de OP externa com referência de 20 posições. Cobrir
header/lote `748/089/C/20/10/045`, A/B, tail, trailers, CRLF/240 e a igualdade
byte a byte do legado. Cobrir limites e rejeições descritos em Review Focus.

- [x] **Step 2: Executar os testes focados para confirmar a falha**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_sicredi.py -k "current_order_payment or account_layout"`

Expected: FAIL porque `generate()` não possui `account_layout` nem writer OP atual.

- [x] **Step 3: Implementar `_SicrediCurrentOrderPaymentBatch` e a seleção pública**

Extrair somente a validação de empresa comum aos perfis atuais. Serializar A e
B para OP com referência de 20 posições, formas e defaults do spec; instanciar
o perfil com `file_layout="089"`, `batch_layout="045"`, tail em branco e
trailer de 18 zeros. Manter o writer legado sem mudanças comportamentais.

- [x] **Step 4: Executar a regressão Sicredi focada**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_sicredi.py tests\test_pagfor_sicredi_cancellation.py tests\test_pagfor_sicredi_account_return.py`

Expected: PASS.

- [x] **Step 5: Criar o commit funcional**

Run: `git add src/pagfor/sicredi.py tests/test_pagfor_sicredi.py && git commit -m "feat(pagfor): adiciona OP atual Sicredi"`

### Task 2: Documentação, verificação e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/specs/2026-12-16-sicredi-order-payment-remittance-design.md`
- Modify: `docs/superpowers/plans/2026-12-16-sicredi-order-payment-remittance.md`

**Interfaces:**
- Consumes: `account_layout="current_089_045"` da Tarefa 1.
- Produces: orientação pública, limites e fronteira de homologação documentados.

- [x] **Step 1: Documentar o perfil OP e a fronteira operacional**

Explicar o opt-in, A+B, limites de valor/itens, formato do convênio, legado
preservado e que retorno/cancelamento/homologação OP ainda não fazem parte do
suporte.

- [x] **Step 2: Executar a suíte completa**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 3: Criar o commit de documentação**

Run: `git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-sicredi-order-payment-remittance-design.md docs/superpowers/plans/2026-12-16-sicredi-order-payment-remittance.md && git commit -m "docs(pagfor): documenta OP atual Sicredi"`

### Task 3: Revisar, integrar e publicar

**Files:**
- Modify: `docs/superpowers/plans/2026-12-16-sicredi-order-payment-remittance.md`

**Interfaces:**
- Consumes: tarefas 1--2 concluídas.
- Produces: entrega revisada, integrada e publicada em `master`.

- [x] **Step 1: Solicitar revisão independente da branch**

Revisar isolamento de perfil, offsets A/B, tamanho de referência, limites,
trailer, compatibilidade legado e documentação de homologação.

- [x] **Step 2: Corrigir achados Critical/Important por TDD e executar a suíte completa**

Run: `C:\Python313\python.exe -m pytest -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 3: Integrar por fast-forward no master e publicar**

Executar a suíte no `master`, fazer push e confirmar que `HEAD` e
`origin/master` apontam ao mesmo commit.

## Self-review

- A Tarefa 1 cobre todo campo e limite novo sem remodelar o domínio de
  pagamentos ou o envelope legado.
- As cinco entradas de maior risco da especificação entram nos testes da
  Tarefa 1 com expectativas literais.
- A Tarefa 2 registra explicitamente o que não foi homologado, lido ou
  cancelado.

## Execução

O usuário já determinou execução contínua, testes, commits e push no
repositório principal. A implementação será nativa, com uma revisão
independente ao final.

## Resultado da revisão

- Não houve achado crítico.
- Dois achados importantes foram corrigidos por TDD: referência OP com espaço
  inicial ou apenas zeros e banco/agência/conta do favorecido apenas com
  zeros agora são rejeitados sem conteúdo parcial.
- Itens menores registrados para acompanhamento: o checkbox histórico do
  commit de documentação e a docstring interna anterior, que ainda cita
  apenas o perfil legado. Não alteram o contrato público nem a remessa.
