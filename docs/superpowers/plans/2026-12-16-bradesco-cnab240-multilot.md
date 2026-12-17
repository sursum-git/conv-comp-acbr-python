# Bradesco CNAB 240 Multilote Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir que o gerador Multipag Bradesco componha lotes CNAB 240 independentes em um único arquivo validado.

**Architecture:** Reutilizar os construtores unitários `_build` e `_build_acbr_darj`; o novo adaptador só validará o contexto, comparará o header, separará Pix e chamará `_assemble_batches`. Os lotes preservam detalhes, totais e trailers já gerados pelos caminhos unitários.

**Tech Stack:** Python 3.12, pytest, CNAB 240 ASCII.

**Spec:** `docs/superpowers/specs/2026-12-16-bradesco-cnab240-multilot-design.md`

## Global Constraints

- Python 3.12 ou superior e nenhuma dependência nova.
- Cada registro gerado deve continuar com 240 posições e CRLF final.
- `GenerationResult` deve manter o contrato de erro atômico, sem conteúdo parcial.
- A geração unitária precisa permanecer byte a byte compatível.
- Homologação bancária não é declarada por esta implementação.

## Review Focus

- Lote Pix misturado com um lote convencional deve retornar erro atômico, em qualquer ordem; coberto na Task 1.
- Pix forma 45 e QR Pix forma 47 devem permanecer no mesmo arquivo Pix; coberto na Task 1.
- Um erro na segunda remessa não pode deixar conteúdo parcial; coberto na Task 1.
- `darj_profile` precisa usar o mesmo caminho em todos os lotes e preservar DDA desabilitado; coberto na Task 1.
- Contexto de arquivo divergente deve ser recusado antes da composição; coberto na Task 1.

---

### Task 1: API e composição multilote Multipag

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_cnab240_multilot.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `_require_batch_remittances(remittances)` e `_assemble_batches(bank, header, batches, file_reserved)` de `pagfor._cnab240`.
- Produces: `BradescoPagForGenerator.generate_batches(remittances: tuple[PaymentRemittance, ...], *, dda: bool = False, darj_profile: str | None = None) -> GenerationResult`.

- [x] **Step 1: Escrever os testes que falham para o contrato multilote Bradesco**

```python
def test_bradesco_generate_batches_preserves_each_validated_lot():
    result = pagfor.BradescoPagForGenerator().generate_batches((account, gps))
    assert result.errors == ()
    assert rows[1:-1] == _renumber(account_rows[1:-1], 1) + _renumber(gps_rows[1:-1], 2)

def test_bradesco_generate_batches_rejects_pix_with_non_pix_atomically():
    result = generator.generate_batches((account, pix))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("remittances", None)]
```

Também cobrir: um lote igual ao unitário, erro tardio, contexto divergente, as duas ordens Pix/não Pix, Pix 45+47 e DARJ de compatibilidade.

- [x] **Step 2: Rodar os testes novos e confirmar a falha por API ausente**

Run: `$env:PYTHONPATH='src'; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'; C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_cnab240_multilot.py -k bradesco`

Expected: FAIL porque `BradescoPagForGenerator` ainda não expõe `generate_batches`.

- [x] **Step 3: Implementar `_build_batches` e `BradescoPagForGenerator.generate_batches` em `src/pagfor/bradesco.py`**

Usar `partial` para selecionar `_build` ou `_build_acbr_darj`, construir todos os lotes antes de chamar `_assemble_batches`, exigir header idêntico e usar a reserva do trailer Bradesco. Identificar a forma do cabeçalho de lote nas posições `11:13`; rejeitar a mistura de `{\"45\", \"47\"}` com outras formas.

- [x] **Step 4: Rodar os testes novos e a regressão direcionada**

Run: `$env:PYTHONPATH='src'; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'; C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests\test_pagfor_bradesco.py tests\test_pagfor_cnab240_multilot.py`

Expected: PASS sem falhas.

- [x] **Step 5: Documentar a API e o limite Pix**

Acrescentar Bradesco à lista de bancos multilote no `README.md` e à seção de cobertura, deixando explícito que Pix e não Pix não se misturam e que a homologação do convênio permanece obrigatória.

- [x] **Step 6: Verificar a documentação e o diff**

Run: `git diff --check`

Expected: saída vazia e exit 0.

- [x] **Step 7: Commit**

```bash
git add src/pagfor/bradesco.py tests/test_pagfor_cnab240_multilot.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-bradesco-cnab240-multilot-design.md docs/superpowers/plans/2026-12-16-bradesco-cnab240-multilot.md
git commit -m "feat(pagfor): habilita multilote Bradesco"
```

## Self-Review

- A Task 1 cobre a API, reaproveitamento do núcleo, isolamento Pix, perfil DARJ, documentação e regressão do Bradesco.
- As interfaces do plano são consistentes com os helpers já usados por Itaú e Sicoob.
- Os cinco riscos de uso estão associados a testes observáveis na Task 1.
- O plano evita alteração dos escritores unitários e não declara homologação bancária.
