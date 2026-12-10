# PagFor Bradesco A Implementation Plan

**Goal:** Gerar pagamentos em conta Bradesco CNAB 240.
**Spec:** `docs/superpowers/specs/2026-12-10-pagfor-bradesco-a-design.md`

1. Criar adaptador público Bradesco e testes RED/GREEN para arquivo 0/1/A/5/9 de 240 posições, versão 089, conta, crédito interno e TED/DOC; garantir lote homogêneo/diagnóstico atômico. Commit `feat: add Bradesco account payments`.
2. Criar exemplo, documentação e teste executável; commit `docs: add Bradesco payment example`.
