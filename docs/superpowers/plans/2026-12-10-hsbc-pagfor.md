# HSBC PagFor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar o adaptador CNAB 240 legado HSBC para as operações A/B, J e O presentes no ACBr.

**Architecture:** Implementar um gerador isolado por causa dos campos e valores fixos HSBC (`020`, `CPG`, `Y2K`, moeda `R$ ` e valores de 13 posições), reutilizando validações e modelos existentes. Não contaminar o núcleo moderno de fornecedores.

**Tech Stack:** Python, helpers CNAB 240 e pytest.

**Spec:** `PagFor.HSBC.GravarTxtRemessa.pas`.

## Global Constraints

- Banco `269` (BancoToStr(pagHSBC)), versão arquivo/lote `020`, cabeçalho com `CPG` e `Y2K`.
- Cobrir lotes homogêneos `AccountPayment`, `BoletoPayment` e `ConcessionPayment` conforme segmentos A/B, J e O.
- Linhas ASCII de 240 bytes, CRLF, contagem e totais específicos do HSBC.
- O J chama o J52 herdado no ACBr. Gerar o J52 convencional com as partes do boleto e rejeitar os dados PIX neste adaptador legado.
- `test_mode` deve ser rejeitado por não existir marcador seguro.

## Review Focus

- Posições especiais de conta sem DV de agência/conta combinado e moeda/valor no A.
- Totais HSBC de 15 posições e traillers com preenchimento correto.
- Valores de A e J com 13 posições, de O com 15 posições e lotes homogêneos.
- Rejeição atômica de PIX, tipos mistos e campos inválidos.
- Nenhuma regressão nos núcleos compartilhados existentes.

### Task 1: Adaptador HSBC

**Files:** criar adaptador, testes, exemplo; modificar exportação e README.

- [x] Escrever e executar testes em falha.
- [x] Implementar gerador HSBC a partir do fonte ACBr.
- [x] Rodar a suíte completa com `C:\anaconda3\python.exe -m pytest -q -W error`.
- [x] Commitar o incremento isolado.
