# Sicoob Pix QR Code Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar cobranças Pix por QR Code Sicoob na forma `47` com J e J52-Pix exclusivo.

**Architecture:** `sicoob._boleto` seleciona o caminho QR quando a cobrança contém dados Pix. Ele reaproveita `_boleto_segments` com um complemento Pix exclusivo; o caminho convencional continua em `_conventional_boleto`.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-sicoob-pix-qr-design.md`

## Global Constraints

- Forma QR: serviço `20`, forma `47`, versão `040`, um J e um J52-Pix por pagamento.
- Chave/URL tem até 79 caracteres ASCII imprimíveis; TXID é obrigatório e tem até 30.
- QR exige código de barras real numérico de 44 posições, lote exclusivo, valores nominal e de pagamento positivos e ausência de sacador/avalista. O valor pago corresponde ao nominal menos o desconto mais o acréscimo.
- J52-Pix usa movimento `01`; o cabeçalho da forma `47` reserva 223–230 em branco.
- Não mudar `models.py` nem serializar um J52 convencional para QR.
- Homologação do convênio continua obrigatória.
- Ruling de execução: README e matriz têm alterações compartilhadas fora desta tarefa; o implementador não as edita. O controlador aplicará os hunks públicos equivalentes no principal limpo após a revisão.

## Review Focus

- O QR deve ter somente dois detalhes físicos, com sequenciais J/J52 e trailers correspondentes.
- A forma 47 não pode aceitar TXID ou chave isolados.
- Código de barras ausente/inválido, valores não positivos ou divergentes, sacador/avalista ou boleto convencional misturado devem falhar sem conteúdo parcial.
- O boleto convencional 30/31 deve continuar usando J52 convencional.
- QR estático e URL dinâmica devem preservar chave/URL e TXID nos offsets 132–240.

---

### Task 1: Forma 47 com testes orientados a posições

**Files:**
- Modify: `tests/test_pagfor_sicoob.py`
- Modify: `src/pagfor/sicoob.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_boleto_segments(payment, sequence, bank, j52_movement="01")`.
- Produces: `_boleto(payment, sequence) -> tuple[list[str], str, int]` com forma `47` para QR e preservação das formas `30/31`.

- [ ] **Step 1: Escrever testes RED de QR estático e URL dinâmica**

Criar cobranças com código de barras real de 44 dígitos, valores positivos, chave/TXID e URL dinâmica sem protocolo; verificar `C/20/47/040`, J/J52-Pix, offsets 132–240, sequenciais, totais, 223–230 em branco e ausência de J52 convencional.

- [ ] **Step 2: Executar o teste RED**

Run: `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py -k qr`

Expected: FAIL porque o escritor convencional rejeita campos Pix.

- [ ] **Step 3: Implementar a seleção QR mínima em `src/pagfor/sicoob.py`**

Chamar `_boleto_segments` normal apenas quando os dois campos Pix forem fornecidos, exigir código de barras real, valores positivos e ausência de sacador/avalista, usando movimento J52 `01`; retornar forma `47` e manter `_conventional_boleto` para os demais boletos. Ajustar o cabeçalho de lote para deixar 223–230 em branco na forma `47`.

- [ ] **Step 4: Verificar GREEN e rejeições**

Adicionar e executar testes para campos Pix incompletos/inválidos, TXID `***`, barcode ausente/inválido, valores não positivos ou divergentes, sacador/avalista, mistura de formas e segunda cobrança inválida sem arquivo parcial.

- [ ] **Step 5: Documentar e verificar regressão**

O controlador atualizará README e matriz no principal limpo para forma 47, retorno manual e homologação. Rodar `C:\anaconda3\python.exe -m pytest -q -W error` e `git diff --check`.

- [ ] **Step 6: Commit seletivo**

Incluir somente código, testes, especificação e plano desta capacidade; o controlador fará a documentação pública depois da revisão.
