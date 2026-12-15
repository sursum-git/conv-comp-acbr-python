# Captura DDA Banrisul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Disponibilizar a captura de títulos DDA Banrisul como parser CNAB 240 de conferência, sem efeitos financeiros.

**Architecture:** Um módulo próprio contém os modelos públicos e as validações específicas do envelope Banrisul. Ele reaproveita a leitura e as conversões estáveis de _cnab240_return, mas controla CRLF e o marcador 0x1A localmente. A documentação e os exports seguem o padrão dos demais leitores DDA.

**Tech Stack:** Python 3, dataclasses, Decimal, pytest e CNAB 240 sem dependências externas.

**Spec:** docs/superpowers/specs/2026-12-15-banrisul-dda-return-design.md

## Global Constraints

- A API pública é parse_banrisul_dda_return(content: bytes), com dataclasses BanrisulDdaReturn e complementos exportados.
- Aceitar somente banco 041, arquivo versão >=084 e lote I/03 versão >=022.
- Exigir registro de 240 bytes, CRLF por linha e um único 0x1A após o último CRLF.
- Exigir exatamente G/H/Y-03 por título, sequência contínua e o mesmo movimento 01, 02 ou 31 nos três segmentos.
- Validar contagens e somas nominais/quantidade de moeda; moeda não 09 exige nominal zero e usa quantidade com cinco casas.
- A API é só de conferência: sem production, is_settled, baixa, agendamento ou deduplicação.
- Reutilizar helpers de _cnab240_return sem modificar o comportamento de parsers existentes.
- Documentar homologação por convênio e não confundir captura DDA com J53.

## Review Focus

- Arquivo com LF isolado, CRLF ausente ou 0x1A extra deve ser recusado; teste no Task 1.
- Movimento 02 deve ser preservado, não interpretado como quitação; teste no Task 1.
- Grupo G/H/Y-03 incompleto, duplicado ou fora de ordem deve ser recusado; teste no Task 1.
- Valor nominal de moeda variável diferente de zero deve ser recusado, e ambos os totais de trailer devem ser comparados; teste no Task 1.
- Dois lotes devem reiniciar a sequência física sem permitir contagens de arquivo erradas; teste no Task 1.

---

### Task 1: Parser, API e documentação da captura DDA Banrisul

**Files:**
- Create: src/pagfor/banrisul_dda_return.py
- Modify: src/pagfor/__init__.py
- Modify: README.md
- Modify: docs/pagfor-cobertura.md
- Create: tests/test_pagfor_banrisul_dda_return.py

**Interfaces:**
- Consumes: bytes CNAB 240 de banco 041, helpers _read_lots, _physical_groups, _read_amount, _read_decimal e _read_date.
- Produces: parse_banrisul_dda_return(content: bytes) e dataclasses públicas BanrisulDdaReturn, Batch, Title, Party, H, Y03 e Payer.

- [ ] **Step 1: Write failing parser tests with literal position-based DDA records**

Cover G/H/Y-03 válido, evento 02, moeda variável, vários lotes, 240 bytes/CRLF/EOF, versões, grupos inválidos, movimento divergente e totais divergentes. Assert public imports and absence of is_settled.

- [ ] **Step 2: Run the new test module to verify it fails because the parser is absent**

Run: C:\anaconda3\python.exe -B -m pytest -q -p no:cacheprovider tests/test_pagfor_banrisul_dda_return.py

Expected: FAIL during import or because parse_banrisul_dda_return does not exist.

- [ ] **Step 3: Implement the models and parser in src/pagfor/banrisul_dda_return.py**

Keep delimiter validation local. Reuse only stable CNAB helpers; require strict G/H/Y-03 and compare both trailer sums before returning data.

- [ ] **Step 4: Export the API and add user-facing coverage documentation**

Document conference-only semantics, required versions, G/H/Y-03 and homologation. Do not claim settlement or automatic reconciliation.

- [ ] **Step 5: Run focused and full regression tests**

Run:
    C:\anaconda3\python.exe -B -m pytest -q -p no:cacheprovider tests/test_pagfor_banrisul_dda_return.py
    C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider

Expected: all passing.

- [ ] **Step 6: Commit**

    git add src/pagfor/banrisul_dda_return.py src/pagfor/__init__.py README.md docs/pagfor-cobertura.md tests/test_pagfor_banrisul_dda_return.py
    git commit -m "feat(pagfor): lê captura DDA Banrisul"

