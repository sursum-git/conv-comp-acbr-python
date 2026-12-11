# Santander IPVA N3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar inclusão IPVA Santander em N3, forma 25 e lote 010.

**Architecture:** Um serializador dedicado constrói o N3 de 240 posições; `SantanderPagForGenerator` apenas o despacha, seleciona o lote 22/25/010 e totaliza a guia.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-santander-ipva-n3-design.md`

## Global Constraints

- Não reutilizar N567 nem alterar GPS/N1, DARF/N2, DPVAT ou licenciamento.
- Arquivo ASCII, 240 posições e CRLF; erro não devolve conteúdo parcial.
- Produção depende de homologação do convênio Santander.

## Review Focus

- N003 deve usar CPF `01` e CNPJ `02`, independentemente do perfil ACBr herdado para N1/N2.
- Versão do lote de IPVA deve ser `010`, não `030`.
- RENAVAM de nove e novo RENAVAM de onze dígitos não podem ambos ficar ausentes/zerados.
- Campo de placa precisa seguir `LLLNNNN`, não o formato Mercosul aceito por outros bancos.
- Uma segunda guia inválida não pode expor as linhas já montadas.

---

### Task 1: Testes RED de N3 Santander

**Files:**
- Modify: `tests/test_pagfor_santander.py`

**Produces:** testes de contrato para inclusão `IpvaPayment` no Santander.

- [x] Escrever teste posicional de CPF/CNPJ, N3, lote `C/22/25/010`, total e trailer.
- [x] Escrever testes de lote com duas guias e de erros atômicos para documento, RENAVAM, UF, município, placa, opção, valor, DPVAT/licenciamento e manutenção.
- [x] Executar os testes focais e confirmar falha porque o Santander ainda rejeita IPVA.

### Task 2: Serializador e despacho

**Files:**
- Create: `src/pagfor/_santander_ipva.py`
- Modify: `src/pagfor/santander.py`
- Test: `tests/test_pagfor_santander.py`

**Interfaces:**
- Produces: `_ipva_segment(payment: IpvaPayment, sequence: int) -> tuple[str, int]`.
- Consumes: `IpvaPayment` e as validações CNAB já existentes.

- [x] Implementar o serializador próprio do N3, incluindo campos 111–230 e as validações do contrato.
- [x] Despachar somente `IpvaPayment` em lote homogêneo, com serviço 22, forma 25 e versão 010.
- [x] Rodar os testes focais e confirmar verde.

### Task 3: Documentação e verificação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Test: `tests/test_pagfor_santander.py`

- [x] Documentar o contrato N3, exclusões e obrigação de homologação.
- [x] Rodar a suíte completa sem cache.
- [x] Fazer mutações de movimento/formato/validação e confirmar que os testes as detectam.
- [x] Fazer stage seletivo e commit local sem push.
