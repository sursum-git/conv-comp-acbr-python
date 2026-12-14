# Captura DDA Santander Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** disponibilizar leitura segura, para conferência, do retorno DDA Santander `I/03/020`.

**Architecture:** criar um adaptador de leitura próprio, reaproveitando somente o envelope CNAB/Santander. O parser modela G/H/Y53 e preserva evidências; nunca invoca regras de baixa ou de deduplicação financeira.

**Tech Stack:** Python 3.12, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-santander-dda-capture-design.md`

## Global Constraints

- Aceitar `G`, `G/H`, `G/Y53` e `G/H/Y53`; exigir `G` primeiro.
- Não adicionar `is_settled`, `production`, baixa, envio ou agendamento.
- Preservar eventos/títulos repetidos e as datas especiais brutas.
- Manter intactos os leitores Santander de conta, boleto, tributo e arrecadação.

## Review Focus

- Conferir todos os offsets do manual v11.7, sobretudo cabeçalho DDA e Y53.
- Conferir sequência física, contagens e fillers sem aplicar regras financeiras.
- Confirmar que a API pública não confunde captura DDA com J53 de pagamento.
- Confirmar testes para H ausente, Y53, moedas e datas especiais.

---

### Task 1: Criar testes de contrato do retorno DDA

**Files:**
- Create: `tests/test_pagfor_santander_dda_return.py`

- [x] Criar fixture CNAB 240 válida para arquivo/lote `033/060/I/03/020` com G, H e Y53.
- [x] Cobrir extração posicional, valores Real, datas especiais, H/Y53 opcionais, títulos repetidos e importação pública.
- [x] Cobrir rejeições de banco, versão, cabeçalho, sequência, ordem, Y53, fillers e contagens.
- [x] Executar o teste novo e confirmar a falha RED pela API ausente.

### Task 2: Implementar o leitor e os modelos públicos

**Files:**
- Create: `src/pagfor/santander_dda_return.py`
- Modify: `src/pagfor/_cnab240_return.py`
- Modify: `src/pagfor/__init__.py`

- [x] Criar dataclasses imutáveis para retorno, lote, título, H e Y53.
- [x] Adicionar conversão decimal reutilizável por escala sem mudar os comportamentos existentes.
- [x] Validar envelope, lote, grupos G/H/Y53, totais e linhas reservadas.
- [x] Exportar todas as APIs públicas.
- [x] Executar o teste novo e confirmar GREEN.

### Task 3: Documentar e validar a regressão

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/plans/2026-12-14-santander-dda-capture.md`

- [x] Documentar a API, ausência de baixa e necessidade de homologação.
- [x] Atualizar a matriz de cobertura Santander.
- [x] Executar os testes Santander focados e a suíte completa.
- [x] Registrar evidências e limitações neste plano.

## Evidências da implementação

- RED: `tests/test_pagfor_santander_dda_return.py` falhou na importação de
  `parse_santander_dda_return`, antes da implementação.
- GREEN focado: `17 passed` no novo arquivo de teste.
- Regressão Santander: `442 passed` em todos os testes Santander.
- Suíte completa: `3828 passed` com `-p no:cacheprovider`.
- O leitor guarda títulos e eventos repetidos, não expõe `is_settled` e não
  aceita um indicador de produção, porque captura DDA não confirma pagamento.

### Task 4: Revisar e publicar

- [x] Solicitar revisão independente da branch.
- [x] Corrigir achados Critical ou Important com teste RED e GREEN.
- [x] Integrar por fast-forward no `master`, executar a suíte no `master` e enviar ao repositório principal.

## Revisão independente

A revisão encontrou um achado Important: C005 usa cinco casas quando o código
da moeda não é Real (`09`), mas o leitor devolvia `None`. O teste foi alterado
para esperar `Decimal("12.34500")`, falhou RED e passou GREEN depois de o
leitor selecionar escala `5` para moeda variável. Não houve achado Critical.
A segunda revisão independente dos offsets e trailers não encontrou achado
Critical ou Important. Após a correção: regressão Santander `442 passed` e
suíte completa `3828 passed`.

## Publicação

- Integrado por fast-forward no `master` a partir de `16347ab` até `5dae1cc`.
- Validação no `master`: `3828 passed` com `-p no:cacheprovider`.
- Push concluído para `origin/master` após o registro de publicação `7d41f19`.

