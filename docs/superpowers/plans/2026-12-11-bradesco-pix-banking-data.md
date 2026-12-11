# Pix Bradesco por dados bancários Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar Pix Bradesco tipo 05 por dados bancários, sem regressão nos Pix por chave.

**Architecture:** `pix_key=None` escolhe um ramo local do Bradesco. `_pix_banking_data` valida e compõe o bloco A; um helper Pix compartilhado formata TXID e mensagem para ser usado pelo B de chave e pelo B05, cujos offsets continuam específicos do Bradesco.

**Tech Stack:** Python 3, dataclasses, pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-bradesco-pix-banking-data-design.md`

## Global Constraints

- No adaptador Bradesco, `pix_key=None` seleciona a iniciação `05`. Esta tarefa altera somente o adaptador Bradesco.
- Preserve os bytes dos modos de chave já suportados e a rejeição de CPF/CNPJ.
- ISPB deve ter exatamente oito dígitos, aceitando `00000000`.
- Cada registro deve permanecer ASCII de 240 posições com CRLF.
- Não emitir segmento C nem alterar o leitor de retorno.

## Review Focus

- Pix estático 01/02/04 continua idêntico; teste existente cobre os bytes.
- `pix_key=""` não pode ser interpretada como tipo 05; teste o diagnóstico `pix_key`.
- CPF e CNPJ devem preservar tipo/zero à esquerda em B05; teste ambos.
- Conta 01/02/03 deve aparecer em A e B; teste parametrizado.
- Um Pix inválido em lote misto deve manter geração atômica; teste diagnóstico com referência.

---

### Task 1: Serialização e testes do Pix B05

**Files:**
- Modify: `src/pagfor/_pix.py:77-98`
- Modify: `src/pagfor/bradesco.py:12,36-65`
- Modify: `tests/test_pagfor_bradesco.py:189-241`

**Interfaces:**
- Consumes: `_pix_banking_data(tax_id, ispb, account_type) -> tuple[str, str]`.
- Produces: helper compartilhado de TXID/mensagem e B05 Bradesco selecionado por `pix_key=None`.

- [ ] **Step 1: Escrever testes falhos de B05**

Teste `pix_key=None` com valores literais nas posições A/B, CPF e CNPJ, tipos
01/02/03, ISPB `00000000`, TXID/mensagem nos limites e lote misto chave/B05.
Teste também entradas inválidas, incluindo chave vazia, e geração atômica.

- [ ] **Step 2: Executar os testes para verificar falha**

Run: `C:\anaconda3\python.exe -m pytest tests\test_pagfor_bradesco.py -q -W error -p no:cacheprovider`
Expected: FAIL porque `pix_key=None` ainda é classificada como chave inválida.

- [ ] **Step 3: Implementar somente o B05**

Criar um helper interno em `_pix.py` para TXID/mensagem com as larguras
recebidas. Fazer `_transfer_b_fields` reutilizá-lo. Em `bradesco.py`, importar
`_pix_banking_data`, usar o ramo B05 quando `pix_key is None` e montar
`B05 ` + inscrição + dados comuns + tipo da conta + 97 espaços, seguido da
reserva e ISPB existentes.

- [ ] **Step 4: Executar os testes focados para verificar sucesso**

Run: `C:\anaconda3\python.exe -m pytest tests\test_pagfor_bradesco.py -q -W error -p no:cacheprovider`
Expected: PASS sem avisos.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_pix.py src/pagfor/bradesco.py tests/test_pagfor_bradesco.py
git commit -m "feat(pagfor): adiciona Pix Bradesco por dados bancários"
```

### Task 2: Documentação de cobertura

**Files:**
- Modify: `README.md:185`
- Modify: `docs/pagfor-cobertura.md:17`
- Add: `docs/superpowers/specs/2026-12-11-bradesco-pix-banking-data-design.md`
- Add: `docs/superpowers/plans/2026-12-11-bradesco-pix-banking-data.md`

**Interfaces:**
- Consumes: comportamento B05 entregue na Task 1.
- Produces: instrução pública para usar `pix_key=None`, limites e ressalva de homologação.

- [ ] **Step 1: Documentar o contrato público**

Documentar dados obrigatórios, A/B posicionais, coexistência com chaves no
mesmo lote, tipos de conta e pendências explicitamente fora de escopo. Registrar
que B05.128–129 segue G101 do manual, diferindo do preenchimento vazio do ACBr
quando sua `PixChave` não é fornecida.

- [ ] **Step 2: Verificar links e referência aos testes**

Run: `rg -n "dados bancários|tipo 05|pix_key=None" README.md docs\pagfor-cobertura.md`
Expected: as instruções e a cobertura aparecem nos dois documentos.

- [ ] **Step 3: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-11-bradesco-pix-banking-data-design.md docs/superpowers/plans/2026-12-11-bradesco-pix-banking-data.md
git commit -m "docs: documenta Pix Bradesco por dados bancários"
```
