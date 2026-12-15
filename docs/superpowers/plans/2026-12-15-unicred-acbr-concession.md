# Unicred ACBr concession remittance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar o O simples de compatibilidade ACBr ao gerador Unicred sem modificar o modo padrão ou o contrato Unimed Lavras.

**Architecture:** Reutilizar o resolvedor de opções e o envelope `_TransferBatch042`; extrair a montagem comum de O para que Unimed e compatibilidade tenham a mesma serialização, diferenciando somente layout/tail e a regra de Nosso Número.

**Tech Stack:** Python 3.12, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-15-unicred-acbr-concession-design.md`

## Global Constraints

- O padrão A/B/J/J52 e o perfil Unimed Lavras permanecem byte a byte compatíveis.
- `acbr_compatibility` é opt-in e não declara homologação ou aceite bancário.
- O envelope é `136/103/C/<serviço>/<forma>/042`, com P014 em branco e O `000`.
- O perfil aceita somente `ConcessionPayment`, até 99.999 itens, sem DDA/W/5/Z.

## Review Focus

- `ConcessionPayment` sem perfil deve continuar rejeitado no modo padrão.
- O perfil Unimed Lavras deve manter `046/01` e rejeitar forma ou indicador extras.
- O genérico deve aceitar Nosso Número, enquanto Unimed continua exigindo-o vazio.
- Itens não-O, DDA, segundo código inválido e limite excedido não podem gerar conteúdo parcial.
- Serviço e forma devem aceitar todos os enums ACBr, preservando `042` e P014 em branco.

---

### Task 1: Contrato O de compatibilidade

**Files:**

- Modify: `tests/test_pagfor_unicred_cooperativa.py`
- Modify: `src/pagfor/unicred_cooperativa.py`

**Interfaces:**

- Consumes: `ConcessionPayment`, `_resolve_acbr_concession_compatibility`, `_concession_segment`, `_TransferBatch042`.
- Produces: `UnicredCooperativaPagForGenerator.generate(..., concession_profile, concession_service, concession_form, concession_debit_indicator)`.

- [x] **Step 1: Write the failing tests.** Cover `13600011C2211042 `, P014 blank, an alternate enum, Nosso Número permitted, invalid options, Unimed isolation, O-only/DDA, invalid second O and the 99.999 limit.
- [x] **Step 2: Run the focused test.** `python -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_cooperativa.py -k acbr_compatibility`; it failed because the profile was not accepted.
- [x] **Step 3: Implement the profile.** Reuse the shared resolver and O serializer; preserve `unimed_lavras_2023` as a separate `046/01` envelope.
- [x] **Step 4: Run `python -m pytest -q -p no:cacheprovider tests/test_pagfor_unicred_cooperativa.py`.** Passed: 74 tests.
- [x] **Step 5: Commit the implementation.** `2967466 feat(pagfor): adiciona O ACBr para Unicred`.

### Task 2: Exemplo e cobertura pública

**Files:**

- Modify: `examples/generate_pagfor_unicred_cooperativa.py`
- Modify: `tests/test_example_pagfor_unicred_cooperativa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**

- Consumes: perfil público da Task 1.
- Produces: CLI `--concessionaria-acbr`, `--servico-acbr` e `--forma-acbr`.

- [x] **Step 1: Write the failing example test.** Invoke `--concessionaria-acbr`; assert `13600011C2211042 ` and P014 em branco.
- [x] **Step 2: Run `python -m pytest -q -p no:cacheprovider tests/test_example_pagfor_unicred_cooperativa.py -k acbr`.** It failed because the option did not exist.
- [x] **Step 3: Add CLI and document the compatibility boundary.** Keep `--concessionaria` as o contrato Unimed e mark the matrix as source compatibility implemented with acceptance pending.
- [x] **Step 4: Run `python -m pytest -q -p no:cacheprovider`.** Passed: 4354 tests.
- [ ] **Step 5: Commit, fast-forward master and push.** Message: `docs(pagfor): documenta O ACBr Unicred`.

## Self-Review

- Task 1 isolates layouts `042` and `046` and covers bytes, limites e diagnósticos.
- Task 2 proves the two public example modes remain distinct and documents the lack of homologação.
- A suíte completa protege os adaptadores que compartilham o resolvedor de compatibilidade.
