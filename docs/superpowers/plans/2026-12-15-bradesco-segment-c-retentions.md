# Segmento C de retenções Bradesco Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir que a remessa Bradesco em conta gere o segmento C de retenções e ajustes com uma API opt-in e reutilizável.

**Architecture:** Um valor público `Cnab240Retention` representa o leiaute C genérico, enquanto `BradescoRetentionPayment` o associa explicitamente a um `AccountPayment`. Um serializador privado concentra as 240 posições comuns. O gerador Bradesco é o único consumidor inicial, mantém o total financeiro do A e usa numeração física crescente para A/B/C.

**Tech Stack:** Python 3.12+, dataclasses, Decimal, pytest e CNAB 240 sem dependências externas.

**Spec:** `docs/superpowers/specs/2026-12-15-bradesco-segment-c-retentions-design.md`

## Global Constraints

- Não adicionar dependências externas.
- Preservar os bytes de todos os fluxos Bradesco sem `BradescoRetentionPayment`.
- Aceitar C somente em inclusão de `AccountPayment`; Pix, boleto, tributos, DDA e manutenção permanecem fora do perfil.
- Validar todos os valores C como `Decimal` não negativo com duas casas e capacidade N15.2.
- Limitar cada lote a 99.999 detalhes físicos; não dividir automaticamente em múltiplos lotes.
- C conta no trailer físico, mas não no total financeiro.
- Manter explícita a divergência: a fonte ACBr fixada não incrementa C; o Python usa sequência física crescente para interoperabilidade e requer homologação Bradesco.

## Review Focus

- Uma conta substituta ausente deve ocupar números zerados e DVs em branco, sem apagar os demais campos C.
- Dois ou mais C de um mesmo pagamento devem ter sequenciais físicos próprios e preservar a ordem de entrada.
- Um lote com conta simples e wrapper deve manter forma, total financeiro e A/B inalterados para a conta simples.
- Um wrapper inválido não pode produzir arquivo parcial nem perder a referência do pagamento válido.
- O pré-flight de limite deve falhar antes de formatar empresa, cabeçalho ou qualquer linha.

---

### Task 1: Modelo de retenção e serializador C reutilizável

**Files:**
- Create: `src/pagfor/_cnab240_segment_c.py`
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Create: `tests/test_pagfor_cnab240_segment_c.py`

**Interfaces:**
- Produces: `Cnab240Retention`, `BradescoRetentionPayment` e `_segment_c(bank_code: str, batch_number: int, sequence: int, retention: Cnab240Retention) -> str`.
- Consumed by Task 2: wrappers públicos e serializador de registro C de 240 posições.

- [ ] **Step 1: Escrever testes que descrevem o C genérico**

Criar um teste com valores literais para todas as posições C, inclusive conta substituta, e testes parametrizados que verificam que valor inválido, conta substituta inválida e conta creditada não ASCII falham com o campo correto. Nomear a alteração de produção que cada teste captura: deslocar uma posição, aceitar centavos fracionados ou emitir campo inválido.

- [ ] **Step 2: Executar os testes para verificar RED**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_pagfor_cnab240_segment_c.py -q`

Expected: FAIL porque o módulo, os modelos e o serializador ainda não existem.

- [ ] **Step 3: Implementar modelos e `_segment_c`**

Adicionar os dois dataclasses em `models.py`, incluí-los na união de `PaymentRemittance.payments` e exportá-los em `pagfor`. Em `_cnab240_segment_c.py`, serializar o prefixo C, cinco montantes N15.2, conta substituta de 20 posições, INSS, conta creditada e reserva. Com `substitute_account=None`, gerar `00000 ` + doze zeros + dois espaços. Usar helpers existentes para largura, conta e centavos.

- [ ] **Step 4: Executar os testes para verificar GREEN**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_pagfor_cnab240_segment_c.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/_cnab240_segment_c.py src/pagfor/models.py src/pagfor/__init__.py tests/test_pagfor_cnab240_segment_c.py
git commit -m "feat(pagfor): adiciona segmento C generico"
```

### Task 2: Integrar C opt-in à remessa Bradesco

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: `BradescoRetentionPayment.payment`, `.retentions` e `_segment_c` da Task 1.
- Produces: A/B/C Bradesco em conta, sequência física contínua e diagnóstico atômico para entradas inválidas.

- [ ] **Step 1: Escrever testes de integração Bradesco**

Adicionar testes para:

1. registro C completo após A/B, com A=00001, B=00002, C=00003 e trailers físico/financeiro literais;
2. dois C e uma conta simples no mesmo lote, com sequências físicas contínuas;
3. rejeição atômica de tupla vazia, wrapper sem `AccountPayment`, retenção inválida e manutenção envolvendo wrapper;
4. mistura de wrapper e Pix rejeitada como lote heterogêneo;
5. pré-flight com `_MAX_ACCOUNT_DETAIL_RECORDS` reduzido por monkeypatch, comprovando que `_company_fields` não é chamado antes do erro.

As expectativas devem derivar dos offsets CNAB, nunca do serializador sob teste.

- [ ] **Step 2: Executar os testes para verificar RED**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_pagfor_bradesco.py -q`

Expected: FAIL porque o gerador não reconhece o wrapper nem emite C.

- [ ] **Step 3: Implementar a integração**

Criar extração e pré-flight privados em `bradesco.py`. Aceitar wrapper e conta simples apenas em lote de conta; calcular detalhes físicos antes de `_company_fields`; aplicar limite 99.999; emitir C após B com sequência física `len(details) + 1`; manter `total += cents` somente para A. Manter as validações e os bytes dos demais caminhos.

- [ ] **Step 4: Executar os testes para verificar GREEN**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_pagfor_bradesco.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/pagfor/bradesco.py tests/test_pagfor_bradesco.py
git commit -m "feat(pagfor): gera segmento C no Bradesco"
```

### Task 3: Exemplo e documentação pública

**Files:**
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: API pública `Cnab240Retention` e `BradescoRetentionPayment` da Task 1.
- Produces: opção de exemplo `--retencoes` e documentação de uso, limites e homologação.

- [ ] **Step 1: Escrever o teste de exemplo**

Adicionar `--retencoes` à matriz de execução do exemplo, esperando A/B/C, forma 01, seis registros totais e arquivo ASCII de linhas CNAB 240.

- [ ] **Step 2: Executar o teste para verificar RED**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_example_pagfor_bradesco.py -q`

Expected: FAIL porque a opção ainda não existe.

- [ ] **Step 3: Implementar exemplo e documentação**

Criar a opção mutuamente exclusiva `--retencoes`, montar uma retenção fictícia explícita e envolver o `AccountPayment`. Documentar o wrapper, posições, limite de 99.999 detalhes, totalização e necessidade de homologação. Atualizar a matriz Bradesco de A/B para A/B/C e registrar que o Python corrige o sequencial omitido pela fonte ACBr.

- [ ] **Step 4: Executar testes focados para verificar GREEN**

Run: `C:\\Python313\\python.exe -m pytest -p no:cacheprovider tests/test_example_pagfor_bradesco.py tests/test_pagfor_bradesco.py tests/test_pagfor_cnab240_segment_c.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add examples/generate_pagfor_bradesco.py tests/test_example_pagfor_bradesco.py README.md docs/pagfor-cobertura.md
git commit -m "docs(pagfor): documenta segmento C do Bradesco"
```

## Self-Review

- **Cobertura da especificação:** Task 1 cobre modelos, serialização e validação; Task 2 cobre geração, sequência, limites, totalização e isolamento; Task 3 cobre exemplo, exportação consumível e documentação.
- **Interfaces:** Task 2 consome somente a assinatura e os dataclasses produzidos pela Task 1. Task 3 consome somente a API pública exportada pela Task 1.
- **Review Focus:** os cinco riscos declarados recebem testes nas Tasks 1 e 2.
- **Proporção:** o plano define nomes, arquivos, testes e limites, mas deixa a implementação idiomática do corpo ao executor.

## Final verification and review

1. Executar `C:\\Python313\\python.exe -m pytest -p no:cacheprovider` na branch inteira.
2. Solicitar revisão independente da branch, com atenção especial à divergência de sequenciamento ACBr e à compatibilidade dos lotes A/B existentes.
3. Corrigir achados Critical ou Important com RED→GREEN; registrar Minor como pendência.
4. Integrar a branch em `master`, executar a suíte completa novamente, fazer push e confirmar que `origin/master` aponta para o commit integrado.
