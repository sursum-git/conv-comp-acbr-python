# Retorno N3 Santander Implementation Plan

**Goal:** Ler o DARF Simples N3 do perfil ACBr Santander somente para conferência.

**Architecture:** Estender o leitor tributário existente com os offsets N3 já
usados pelo helper federal comum. O dispatcher multilote apenas acrescenta a
forma `18` à rota tributária; nenhuma regra de baixa é relaxada.

**Spec:** `docs/superpowers/specs/2026-12-17-santander-n3-return-design.md`

## Task 1: N3 manual no retorno Santander

**Files:** `src/pagfor/santander_tax_return.py`, `src/pagfor/santander_return.py`,
`tests/test_pagfor_santander_tax_return.py`, `tests/test_pagfor_santander_return.py`,
`README.md`, `docs/pagfor-cobertura.md`

- [x] Escrever testes vermelhos para N3 direto e no dispatcher multilote.
- [x] Ler os campos N3 e manter `is_settled=False` em produção.
- [x] Documentar a fronteira de compatibilidade ACBr e homologação.
- [x] Executar a suíte focada Santander, revisão e publicar no `master`.
