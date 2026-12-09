# PagFor GARE-SP N4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar GARE-SP ICMS, DR e ITCMD em N/N4.

**Architecture:** `GareSpPayment` terá `tax_type`; o gerador seleciona forma 22/23/24 em lote 98 e acrescenta N4 ao N físico.

**Tech Stack:** Python, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-pagfor-gare-sp-n4-design.md`

## Global Constraints

- Registros ASCII 240/CRLF; Decimal; diagnóstico sem conteúdo parcial.
- Fluxos existentes inalterados; homologação BB obrigatória.

## Review Focus

- Os três `tax_type` devem gerar 22/23/24.
- IE, etiqueta, referência e parcela respeitam larguras numéricas.
- Receita positiva; multa/juros permitem zero.
- CPF/CNPJ e datas inválidos falham.
- Lote misto falha.

### Task 1: Modelo

- [ ] RED para `GareSpPayment`; criar frozen/slotted, exportar e estender união da remessa.
- [ ] Foco e suíte; commit `feat: add GARE SP payment model`.

### Task 2: Gerador N4

- [ ] RED para cabeçalhos 9822/9823/9824, N4 e validações.
- [ ] Implementar serialização e lote exclusivo, com totais.
- [ ] Foco e suíte; commit `feat: generate Banco do Brasil GARE SP N4`.

### Task 3: Exemplo e documentação

- [ ] RED subprocesso, exemplo ICMS e README com escopo/homologação.
- [ ] Foco e suíte; commit `docs: add Banco do Brasil GARE SP example`.
