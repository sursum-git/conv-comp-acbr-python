# Caixa Linked Funds Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas Caixa opt-in para fundos vinculados com CPF/CNPJ do favorecido em O/N2.217--230.

**Architecture:** Um wrapper Caixa mantém os modelos bancários genéricos intactos. O gerador reconhece somente lotes exclusivos do wrapper, serializa seu pagamento interno pelos caminhos atuais e altera apenas as 14 posições documentadas.

**Tech Stack:** Python 3.13, dataclasses, Decimal, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-caixa-linked-funds-design.md`

## Global Constraints

- Aceitar somente `ConcessionPayment` e `DarfPayment` em inclusão Caixa.
- Validar CPF/CNPJ; CPF ocupa 14 posições com três zeros à esquerda e exige homologação.
- Não aceitar GPS, A, J, Pix, FGTS ou cancelamento neste perfil.
- Não alterar a serialização de pagamentos Caixa não envolvidos nem outros bancos.

## Review Focus

- CNPJ deve ocupar exatamente O/N2.217--230, sem deslocar ocorrência 231--240.
- CPF válido deve ser zfill(14), com dígito verificador validado antes de gerar o arquivo.
- Lote de wrappers com O e N2 misturados deve falhar antes de retornar conteúdo.
- Wrapper com tipo interno não suportado deve devolver diagnóstico com a referência correta.
- Tentativa de cancelamento com o wrapper deve continuar rejeitada, sem arquivo parcial.

---

### Task 1: Wrapper e serialização Caixa para fundos vinculados

**Files:**
- Create: `docs/superpowers/specs/2026-12-16-caixa-linked-funds-design.md`
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/__init__.py`
- Modify: `src/pagfor/caixa.py`
- Modify: `tests/test_pagfor_caixa.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Produces: `CaixaLinkedFundsPayment(payment: ConcessionPayment | DarfPayment, beneficiary_tax_id: str)`.
- Produces: Caixa internal normalizer for a valid 14-position beneficiary CPF/CNPJ.
- Consumes: existing `_concession_segment` and `_tax_segment`, preserving only `detail[216:230]`.

- [x] **Step 1: Escrever testes RED posicionais e de rejeição**

Adicionar testes para CNPJ em O.217--230, CPF zero-padded em N2.217--230, envelope/total inalterados, tipos internos inválidos, documento inválido, mistura O/N2 e tentativa de cancelamento. Confirmar que `CaixaLinkedFundsPayment` é importável de `pagfor`.

- [x] **Step 2: Executar os testes em RED**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_caixa.py -k linked_funds -v -p no:cacheprovider`
Expected: FAIL porque o wrapper e o caminho Caixa não existem.

- [x] **Step 3: Implementar wrapper e lote exclusivo**

Adicionar o dataclass/export público. Em `caixa.py`, reconhecer o wrapper somente em `generate`, validar o tipo interno e `beneficiary_tax_id`, e substituir `detail[216:230]` depois do serializador O ou N2. Não permitir que o wrapper passe por nenhuma rota de cancelamento.

- [x] **Step 4: Documentar o limite de homologação**

Atualizar README e matriz: extensão Caixa, O/N2 somente, CPF preenchido à esquerda por decisão do adaptador e homologação obrigatória; não chamar de paridade ACBr.

- [x] **Step 5: Verificar GREEN e regressões Caixa**

Run: `C:/Python313/python.exe -m pytest tests/test_pagfor_caixa.py tests/test_pagfor_caixa_concession_return.py tests/test_pagfor_caixa_tax_return.py -v -p no:cacheprovider`
Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-16-caixa-linked-funds-design.md docs/superpowers/plans/2026-12-16-caixa-linked-funds.md src/pagfor/models.py src/pagfor/__init__.py src/pagfor/caixa.py tests/test_pagfor_caixa.py
git commit -m "feat(pagfor): suporta fundos vinculados Caixa"
```

## Self-Review

- O wrapper não polui modelos genéricos nem muda a saída normal da Caixa.
- Todas as posições e a fronteira com ocorrências estão cobertas por teste.
- O comportamento não homologado, o CPF preenchido e as exclusões foram documentados.
- Nenhuma rota não evidenciada pelo manual foi adicionada.
