# Santander DPVAT N4 e licenciamento N5 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar inclusões Santander de DPVAT SP/MG e licenciamento SP/MG/PR em segmentos N próprios de 240 posições.

**Architecture:** Dois serializadores exclusivos produzem N4 e N5. Eles usam apenas helpers puros do N3/IPVA; o gerador Santander despacha lotes homogêneos, seleciona forma 27 ou 26 e preserva a totalização CNAB existente.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-santander-dpvat-licenciamento-design.md`

## Global Constraints

- Não reutilizar N567/ACBr, não alterar o resultado N3/IPVA e não incluir DPVAT PR.
- Arquivo ASCII, 240 posições e CRLF; qualquer erro retorna `content=None`.
- Produção depende de homologação do convênio Santander.

## Review Focus

- N4 deve ter 56 brancos após o novo RENAVAM; N5, 55 após o byte de retirada de CRLV.
- Lotes 26 e 27 devem usar versão `010`, não `030`.
- PR em DPVAT deve falhar explicitamente em vez de receber a opção fixa `5`.
- Licenciamento PR exige opção `1`/`2`; SP aceita somente retirada `2`; MG/PR exigem retirada `0`.
- RENAVAM físico de 12 dígitos só é aceito com zero inicial e deve coincidir com sua forma lógica de 11 na chave de duplicidade.
- DPVAT repete por RENAVAM lógico+exercício; licenciamento repete por RENAVAM lógico, sempre antes de serializar.
- A segunda guia inválida não pode retornar as linhas da primeira.

---

### Task 1: Testes RED dos novos segmentos

**Files:**
- Modify: `tests/test_pagfor_santander.py`

**Produces:** contrato posicional e de rejeição para DPVAT/Licenciamento Santander.

- [x] Escrever testes de N4 SP/MG, N5 SP/MG/PR, cabeçalhos, offsets, totais e segundo item.
- [x] Escrever rejeições de DPVAT PR, UF/opções/CRLV inválidos, `due_date`, manutenção, duplicidade e lote misto.
- [x] Executar os testes focais e confirmar que falham porque o Santander ainda rejeita as duas guias.

### Task 2: Serializadores próprios e despacho

**Files:**
- Create: `src/pagfor/_santander_vehicle_taxes.py`
- Modify: `src/pagfor/santander.py`
- Test: `tests/test_pagfor_santander.py`

**Interfaces:**
- Produces: `_dpvat_segment(payment: DpvatPayment, sequence: int) -> tuple[str, int]`.
- Produces: `_licensing_segment(payment: LicensingPayment, sequence: int) -> tuple[str, int]`.

- [x] Implementar N4 e N5 de 240 posições com as validações delimitadas no contrato.
- [x] Despachar somente lotes homogêneos e selecionar serviço 22, formas 27/26 e versão 010.
- [x] Executar os testes focais e confirmar verde.

### Task 3: Documentação e verificação

**Files:**
- Modify: `docs/superpowers/specs/2026-12-11-santander-dpvat-licenciamento-design.md`
- Modify: `docs/superpowers/plans/2026-12-11-santander-dpvat-licenciamento.md`
- Test: `tests/test_pagfor_santander.py`

- [x] Documentar o escopo por UF, exclusões, RENAVAM e homologação Santander.
- [x] Rodar a suíte completa sem cache e mutações de opção/offset/forma.
- [x] Fazer stage seletivo e commit local sem push.
