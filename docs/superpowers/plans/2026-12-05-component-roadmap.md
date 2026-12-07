# Component Roadmap Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publicar README e roadmap por componente para o projeto de conversão Python do ACBr.

**Architecture:** O README é a entrada pública e aponta para um roadmap separado. O roadmap organiza componentes por prioridade, sem transformar itens planejados em suporte implementado.

**Tech Stack:** Markdown e o conjunto de testes Python existente.

**Spec:** `docs/superpowers/specs/2026-12-05-component-roadmap-design.md`

## Global Constraints

- O núcleo continua Python nativo, independente de ACBrLib e Odoo.
- SPED/EFD ICMS/IPI é o primeiro componente; validação PVA permanece pendente.
- Componentes com ACBrLib devem preferir a biblioteca existente, não uma conversão Python.
- Não prometer suporte não implementado.

## Review Focus

- Verificar que a descrição pública não identifica o projeto como exclusivo de SPED.
- Verificar que todo item planejado é explicitamente marcado como planejado.
- Verificar que a limitação de validação PVA do EFD é preservada.
- Verificar que a decisão sobre ACBrLib é visível para cada componente listado.
- Executar a suíte Python para confirmar que a documentação não afeta o pacote.

---

### Task 1: Criar README público

**Files:**
- Create: `README.md`

- [ ] Escrever o README com propósito amplo, princípios e estado atual do EFD.
- [ ] Incluir instrução de execução da suíte e link para `docs/roadmap.md`.
- [ ] Confirmar que o README não apresenta validação PVA como concluída.
- [ ] Commit: `docs: add public project overview`

### Task 2: Criar roadmap por componente

**Files:**
- Create: `docs/roadmap.md`

- [ ] Criar categorias e tabela com componente, finalidade, decisão ACBrLib/Python, prioridade e estado.
- [ ] Marcar EFD ICMS/IPI como parcial e demais itens como planejamento, com limitações explícitas.
- [ ] Executar `python -m pytest -p no:cacheprovider` e confirmar a suíte verde.
- [ ] Commit: `docs: add component roadmap`

## Self-review

- O plano cobre os dois documentos definidos na especificação.
- Nenhum item altera código, dependências ou comportamento fiscal.
- Os cinco riscos de comunicação pública são cobertos pelo README, roadmap e verificação final.
