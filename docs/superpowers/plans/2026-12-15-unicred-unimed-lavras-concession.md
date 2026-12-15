# Arrecadação Unicred Unimed Lavras Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar Segmento O para o perfil contratual Unimed Lavras da Unicred, em opt-in explícito.

**Architecture:** Uma subclasse privada do envelope Unicred 042 serializa exclusivamente `ConcessionPayment`, usando o helper compartilhado de O e o trailer comum. A API escolhe o subperfil por nome e exige o serviço 20 ou 22.

**Tech Stack:** Python 3, dataclasses imutáveis, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-unicred-unimed-lavras-concession-design.md`

## Global Constraints

- Não alterar os bytes produzidos pela Unicred padrão `103/042`.
- Aceitar o novo fluxo somente com `concession_profile="unimed_lavras_2023"` e serviço explícito `20` ou `22`.
- Aceitar somente O de inclusão, com Nosso Número vazio e até 99.999 pagamentos.
- Documentar que o perfil é contratual, exclusivo da Unimed Lavras e depende de homologação.
- Não adicionar dependências externas.

## Review Focus

- O serviço deve estar em 10–11 e a forma `11`/versão `046` em 12–16 do header de lote.
- P014 deve conter `01` exatamente nas posições 223–224.
- O total e as quantidades devem contar apenas O, com dois trailers por lote/arquivo.
- Nenhum `ConcessionPayment` pode ser aceito sem opt-in.
- O perfil não pode converter A/B, J/J52, Pix ou FGTS silenciosamente.

---

### Task 1: Perfil O-only e API opt-in

**Files:**
- Modify: `src/pagfor/_cnab240_transfer_042.py`
- Modify: `src/pagfor/unicred_cooperativa.py`
- Modify: `tests/test_pagfor_unicred_cooperativa.py`

- [ ] **Step 1: Escrever testes RED para o contrato e os cabeçalhos**

Adicionar `ConcessionPayment` de fixture e testes para serviços 20/22, cabeçalho `046`, P014 `01`, O, trailers, perfil obrigatório e perfil/serviço inválidos.

- [ ] **Step 2: Confirmar a falha inicial**

Run: `python -m pytest tests/test_pagfor_unicred_cooperativa.py -q -p no:cacheprovider`

Expected: FAIL porque a API ainda não aceita o perfil contratual.

- [ ] **Step 3: Implementar o subperfil**

Parametrizar apenas o limite do helper 042; criar subclasse Unicred O-only que reutilize `_concession_segment`, imponha Nosso Número vazio e retorne forma 11, serviço selecionado, lote 046 e débito 01. Selecionar a instância pela API pública.

- [ ] **Step 4: Cobrir rejeições e regressão**

Testar mistura, A/B/J, `dda`, barcode/valor/texto/Nosso Número inválidos, atomicidade e limite. Rodar o arquivo completo de testes Unicred.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_cnab240_transfer_042.py src/pagfor/unicred_cooperativa.py tests/test_pagfor_unicred_cooperativa.py
git commit -m "feat(pagfor): adiciona perfil Unicred Unimed Lavras"
```

### Task 2: Exemplo e documentação

**Files:**
- Modify: `examples/generate_pagfor_unicred_cooperativa.py`
- Modify: `tests/test_example_pagfor_unicred_cooperativa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

- [ ] **Step 1: Expor exemplo de concessionária**

Adicionar opção de exemplo que passa perfil e serviço explicitamente e verificar seus bytes no teste de exemplo.

- [ ] **Step 2: Registrar escopo e homologação**

Substituir a pendência genérica pela disponibilidade contratual, mantendo explícitos o limite, a necessidade do perfil, ambos os serviços e a não generalização para outros convênios.

- [ ] **Step 3: Verificar e commitar**

Run: `git diff --check && python -m pytest tests/test_pagfor_unicred_cooperativa.py tests/test_example_pagfor_unicred_cooperativa.py -q -p no:cacheprovider`

Expected: exit 0.

```bash
git add examples/generate_pagfor_unicred_cooperativa.py tests/test_example_pagfor_unicred_cooperativa.py README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta perfil Unicred Unimed Lavras"
```

### Task 3: Verificação e publicação

- [ ] **Step 1: Executar a suíte completa**

Run: `python -m pytest -q -p no:cacheprovider`

- [ ] **Step 2: Revisar escopo**

Run: `git diff master...HEAD --check && git status --short`

- [ ] **Step 3: Mesclar e enviar para a principal**

Run: `git -C <main> merge --ff-only codex/unicred-unimed-lavras-concession && git -C <main> push origin master`

## Self-Review

- Task 1 fixa o contrato e preserva a Unicred convencional.
- Task 2 mostra o uso correto e evita confundir o perfil com suporte genérico.
- Task 3 garante regressão, limpeza e publicação na principal.
