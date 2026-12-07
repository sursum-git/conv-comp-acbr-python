# Exemplo EFD e ACBrPagFor Banco do Brasil Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar um exemplo executável de EFD ICMS/IPI e um gerador de remessa CNAB 240 Banco do Brasil para pagamentos em conta pelo Segmento A.

**Architecture:** O exemplo consome exclusivamente a API pública de `efd_fiscal`. O novo pacote `pagfor` terá domínio normalizado, diagnósticos e um gerador Banco do Brasil separado, para que próximos bancos possam reutilizar os modelos sem compartilhar posições CNAB.

**Tech Stack:** Python 3.12+, dataclasses, Decimal, biblioteca padrão e pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-efd-example-pagfor-bb-design.md`

## Global Constraints

- Não usar dependências externas nem integração Odoo/bancária.
- Gerar somente um lote de serviço 20 por remessa nesta entrega.
- Gerar registros 0, 1, A, 5 e 9 do Banco do Brasil, com 240 caracteres ASCII e CRLF.
- Aceitar favorecido de qualquer banco sem inferir câmara, TED/DOC ou seus códigos.
- Em erro, retornar diagnósticos e nunca conteúdo parcial.

## Review Focus

- Texto acentuado ou caracteres fora de ASCII deve preservar a largura fixa após normalização.
- Todos os registros, inclusive trailers, devem ter exatamente 240 caracteres antes de CRLF.
- Os contadores de registro/lote não podem se desalinhar com múltiplos pagamentos.
- `Decimal` deve evitar arredondamento binário em valores de centavos.
- Dados de favorecido externo devem manter banco, câmara e códigos TED/DOC nas posições do Segmento A.

---

### Task 1: Exemplo executável de EFD ICMS/IPI

**Files:**
- Create: `examples/generate_efd_full.py`
- Create: `tests/test_example_efd.py`

**Interfaces:**
- Consumes: `efd_fiscal.EfdFiscalGenerator`, `EfdInput` e dataclasses já públicas.
- Produces: script executável que grava `efd_icms_ipi.txt` no diretório corrente.

- [ ] **Step 1: Escrever o teste que executa o script em diretório temporário.**

O teste deve chamar `runpy.run_path` com `cwd` temporário, conferir a criação de `efd_icms_ipi.txt`, conteúdo não vazio e início `|0000|`.

- [ ] **Step 2: Executar o teste e confirmar a falha porque o exemplo não existe.**

Run: `python -m pytest tests/test_example_efd.py -q`
Expected: FAIL por arquivo ausente.

- [ ] **Step 3: Implementar o exemplo com dados completos, sem importar testes.**

Montar empresa, contador, participante, produto, documento de entrada e saída, apuração, inventário e contas usando a API pública; validar `result.errors` e gravar `result.content` como bytes.

- [ ] **Step 4: Executar o teste específico.**

Run: `python -m pytest tests/test_example_efd.py -q`
Expected: PASS.

- [ ] **Step 5: Executar a suíte completa e registrar o resultado.**

Run: `python -m pytest -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add examples/generate_efd_full.py tests/test_example_efd.py
git commit -m "Add EFD usage example"
```

### Task 2: Domínio e diagnósticos do PagFor

**Files:**
- Create: `src/pagfor/__init__.py`
- Create: `src/pagfor/models.py`
- Create: `src/pagfor/diagnostics.py`
- Create: `tests/test_pagfor_models.py`

**Interfaces:**
- Produces: `Company`, `BankAccount`, `Beneficiary`, `AccountPayment`, `PaymentRemittance`, `Diagnostic`, `GenerationResult`.
- Consumes: tipos padrão `date`, `datetime`, `Decimal`.

- [ ] **Step 1: Escrever testes de construção e imutabilidade dos modelos.**

Cobrir pagamento para banco 001 e para banco externo, com todos os campos explícitos; confirmar que modelos são `frozen`.

- [ ] **Step 2: Executar os testes e confirmar falha de importação.**

Run: `python -m pytest tests/test_pagfor_models.py -q`
Expected: FAIL por `pagfor` ausente.

- [ ] **Step 3: Criar o domínio mínimo e as estruturas de resultado.**

Usar dataclasses imutáveis e tipos explícitos; não incluir campos de segmentos J/N/O, retorno ou regras do Odoo.

- [ ] **Step 4: Executar testes de modelos.**

Run: `python -m pytest tests/test_pagfor_models.py -q`
Expected: PASS.

- [ ] **Step 5: Commit.**

```bash
git add src/pagfor tests/test_pagfor_models.py
git commit -m "Add PagFor payment models"
```

### Task 3: Gerador CNAB 240 Banco do Brasil

**Files:**
- Create: `src/pagfor/banco_do_brasil.py`
- Create: `src/pagfor/generator.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_banco_do_brasil.py`

**Interfaces:**
- Consumes: `PaymentRemittance` e seus pagamentos.
- Produces: `PagForGenerator.generate(remittance: PaymentRemittance) -> GenerationResult`.

- [ ] **Step 1: Escrever testes de uma remessa válida com um favorecido externo.**

Fixar `generated_at`; testar cinco linhas `0, 1, A, 5, 9`, comprimento 240, CRLF, ASCII, código 001, banco destino/câmara/TED/DOC no Segmento A, total do lote e contadores nos trailers.

- [ ] **Step 2: Executar os testes e confirmar a falha por gerador ausente.**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`
Expected: FAIL por importação ou símbolo ausente.

- [ ] **Step 3: Implementar formatação fixa e geração dos registros.**

Criar auxiliares privados para normalizar ASCII/maiúsculas, preencher alfanuméricos e numéricos, serializar valores `Decimal` com duas casas e validar a largura de cada linha. Gerar 0, 1, um A por pagamento, 5 e 9 em memória.

- [ ] **Step 4: Executar os testes do layout.**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q`
Expected: PASS.

- [ ] **Step 5: Acrescentar testes de erros e múltiplos pagamentos.**

Cobrir dados obrigatórios ausentes, valor zero/negativo, identificadores não numéricos e dois Segmentos A com totais/contadores atualizados; verificar `content is None` nos erros.

- [ ] **Step 6: Executar os testes e a suíte completa.**

Run: `python -m pytest tests/test_pagfor_banco_do_brasil.py -q; python -m pytest -q`
Expected: PASS.

- [ ] **Step 7: Commit.**

```bash
git add src/pagfor tests/test_pagfor_banco_do_brasil.py
git commit -m "Add Banco do Brasil PagFor generator"
```

### Task 4: Documentação de uso do PagFor

**Files:**
- Create: `examples/generate_pagfor_banco_do_brasil.py`
- Create: `tests/test_example_pagfor.py`

**Interfaces:**
- Consumes: API pública de `pagfor`.
- Produces: script que grava `pagamentos_bb.rem` no diretório corrente.

- [ ] **Step 1: Escrever teste que executa o exemplo isoladamente.**

Confirmar que o arquivo existe, tem cinco linhas de 240 caracteres e começa pelo banco 001.

- [ ] **Step 2: Executar e confirmar a falha por exemplo ausente.**

Run: `python -m pytest tests/test_example_pagfor.py -q`
Expected: FAIL.

- [ ] **Step 3: Implementar o exemplo sem importar fixtures ou testes.**

Montar dados de empresa, conta, favorecido em outro banco, pagamento e remessa com instante fixo; verificar erros e gravar o conteúdo.

- [ ] **Step 4: Executar todos os testes e o script.**

Run: `python -m pytest -q; python examples/generate_pagfor_banco_do_brasil.py`
Expected: PASS; criação de `pagamentos_bb.rem` no diretório corrente.

- [ ] **Step 5: Remover o artefato gerado e commit.**

```bash
Remove-Item -LiteralPath pagamentos_bb.rem
git add examples/generate_pagfor_banco_do_brasil.py tests/test_example_pagfor.py
git commit -m "Add PagFor Banco do Brasil example"
```

### Task 5: Atualizar escopo público do pacote

**Files:**
- Modify: `pyproject.toml`
- Create: `README.md`
- Create: `tests/test_package_metadata.py`

**Interfaces:**
- Produces: metadados de distribuição abrangendo EFD e PagFor e instruções mínimas de execução.

- [ ] **Step 1: Escrever teste de metadados.**

Confirmar que o nome e a descrição representam o conjunto de componentes, não apenas EFD.

- [ ] **Step 2: Executar e confirmar falha com os metadados atuais.**

Run: `python -m pytest tests/test_package_metadata.py -q`
Expected: FAIL.

- [ ] **Step 3: Atualizar `pyproject.toml` e criar README.**

Documentar o escopo atual, limites de homologação, como executar ambos os exemplos e que PagFor cobre somente Banco do Brasil/Segmento A nesta versão.

- [ ] **Step 4: Executar toda a suíte.**

Run: `python -m pytest -q`
Expected: PASS.

- [ ] **Step 5: Commit.**

```bash
git add pyproject.toml README.md tests/test_package_metadata.py
git commit -m "Document EFD and PagFor components"
```
