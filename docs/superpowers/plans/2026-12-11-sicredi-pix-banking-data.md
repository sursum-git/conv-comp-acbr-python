# Sicredi Pix Banking Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar Pix Sicredi por dados bancários (iniciação `05`) no CNAB 240 PagFor, preservando os Pix por chave existentes.

**Architecture:** `pix_key=None` seleciona a variante apenas no escritor Sicredi. Um helper de Pix normaliza CPF/CNPJ + ISPB + tipo de conta; o adaptador conserva a infraestrutura A/B, sequenciamento e trailers atual e grava o B especial do manual Sicredi.

**Tech Stack:** Python 3.12+, dataclasses, Decimal e pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-sicredi-pix-banking-data-design.md`

## File Structure

- `src/pagfor/models.py`: admite o valor `None` para o argumento obrigatório `pix_key`.
- `src/pagfor/_pix.py`: valida/formata o bloco reutilizável de 24 posições.
- `src/pagfor/sicredi.py`: seleciona a iniciação `05` e grava B próprio sem mudar 01–04.
- `tests/test_pagfor_sicredi.py`: fixa layout, compatibilidade, totais e erros atômicos.
- `README.md` e `docs/pagfor-cobertura.md`: tornam o contrato e a divergência rastreáveis.

## Global Constraints

- O construtor exige `pix_key`. O chamador passa `pix_key=None` explicitamente para selecionar o tipo `05` no Sicredi.
- Tipo `05` exige `Beneficiary`, conta válida, `account_type` em `01`, `02`, `03` e ISPB de oito dígitos, inclusive `00000000` para o Banco do Brasil.
- O B tipo `05` usa `B05 `, inscrição em 18–32, TXID em 33–62, brancos em 63–67, bloco de 24 em 68–91 e brancos em 92–240.
- `account_digit=" "` continua sendo normalizado para `0` no A, como no Pix Sicredi atual.
- `message` não é aceito no tipo `05`; `pix_txid` é opcional e limitado às 30 posições existentes.
- Pix estático 01–04, inclusive seus bytes, não pode mudar.
- O manual vigente do Sicredi prevalece sobre o ramo divergente do ACBr `2784a56`; registrar a diferença e manter homologação pendente.

## Review Focus

- Uma chave vazia não seleciona o tipo `05`, inclusive quando há ISPB. Testar o seletor na Task 1.
- O escritor preserva os zeros à esquerda do ISPB, inclusive os oito zeros do Banco do Brasil. Ausência, tamanho errado e texto falham em `ispb`. Testar na Task 1.
- `IdentifiedParty`, conta ausente, DV vazio, `account_type` inválido e mensagem não vazia devem dar diagnóstico atômico. DV com um espaço vira `0` no A. Testar na Task 1.
- CPF e CNPJ usam indicador/inscrição em 18–32, mas somente 14 dígitos em 68–81; testar na Task 1.
- Lote misto de chave estática e tipo 05 mantém seis detalhes, trailers e soma; testar na Task 1.

---

### Task 1: Contrato Pix e escritor Sicredi

**Files:**
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/_pix.py`
- Modify: `src/pagfor/sicredi.py`
- Modify: `tests/test_pagfor_sicredi.py`

**Interfaces:**
- Produces: `PixTransferPayment(..., pix_key: str | None, ...)`.
- Produces: `_pix_banking_data(tax_id: str, ispb: str | None, account_type: str | None) -> tuple[str, str]`, com inscrição de 15 posições e bloco de 24.
- Consumes: `Beneficiary.bank_account`, `PixTransferPayment.ispb`, `_account`, `_identifier`, `_record` e `_segment_a`.

- [x] **Step 1: Escrever testes RED de tipo 05 e compatibilidade estática**

Em `tests/test_pagfor_sicredi.py`, crie pagamentos com `pix_key=None`, `Beneficiary`, CPF e CNPJ. Afirme A com câmara `009` e conta real, B de 240 posições com `B05 `, inscrição, TXID, cinco brancos, bloco `documento14 + ISPB8 + tipo2` em 68–91 e reserva até 240. Preserve uma asserção byte a byte de 01–04.

- [x] **Step 2: Executar RED do tipo 05**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_sicredi.py -k banking_data -W error -p no:cacheprovider`

Expected: FAIL porque `None` ainda é tratado como chave Pix inválida.

O RED executado cobriu todo o arquivo de testes Sicredi, sem o filtro `-k banking_data`. Foram 10 falhas esperadas e 61 testes aprovados. O fluxo anterior tratava os pagamentos com `pix_key=None` como Pix por chave e rejeitava campos do tipo `05` ou produzia diagnósticos divergentes.

- [x] **Step 3: Implementar anotação e bloco de dados bancários**

Em `models.py`, altere apenas a anotação de `pix_key` para `str | None`. Em `_pix.py`, implemente `_pix_banking_data` com `_registration` e `_digits`: aceite somente `01`/`02`/`03`, exija ISPB de exatamente oito dígitos, inclusive `00000000`, e retorne inscrição e `inscrição[1:] + ISPB + tipo`. Não altere `_transfer_b_fields`.

- [x] **Step 4: Implementar ramo Sicredi tipo 05**

Em `_SicrediBatch._pix_segments`, preserve literalmente o caminho para `pix_key` não nulo. Para `None`, exija `Beneficiary`, reutilize a montagem de conta de A e a normalização existente de DV em branco, rejeite mensagem não vazia, formate TXID com `_identifier` quando fornecido e crie B com os campos/padding da especificação. Use o helper da etapa anterior para 68–91.

- [x] **Step 5: Cobrir erro atômico, lote misto e limites**

Verifique os zeros à esquerda e os oito zeros do Banco do Brasil nas posições 82–89 de B. Adicione casos de ISPB ausente ou malformado, tipo de conta inválido, favorecido sem `Beneficiary`, mensagem, conta inválida e DV vazio. Confira `account_digit=" "` gravado como `0`. Ponha cada erro após um Pix válido e confirme conteúdo ausente e referência correta. Adicione lote misto de chave estática e tipo 05 e confira sequenciais, trailers e totalização única.

- [x] **Step 6: Executar GREEN e regressão Sicredi**

Run: `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_sicredi.py -W error -p no:cacheprovider`

Expected: PASS, incluindo Pix por chave, boleto, tributos e cancelamento.

GREEN com 71 testes Sicredi e 3.279 na suíte completa, ambos com `-W error -p no:cacheprovider`. Dez remessas por chave ficaram idênticas byte a byte às da base `e5d05a4`.

- [x] **Step 7: Commit seletivo do núcleo**

```powershell
git add src/pagfor/models.py src/pagfor/_pix.py src/pagfor/sicredi.py tests/test_pagfor_sicredi.py
git commit -m "feat(pagfor): adiciona Pix Sicredi por dados bancários"
```

Commit `fdc20ef599a20b613d7a992ed7bf0f1d8999f9e1`. Revisão independente aprovada sem achados críticos ou importantes.

### Task 2: Documentação e rastreabilidade

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `docs/superpowers/specs/2026-12-11-sicredi-pix-banking-data-design.md`
- Modify: `docs/superpowers/plans/2026-12-11-sicredi-pix-banking-data.md`

**Interfaces:**
- Documents: `PixTransferPayment(..., pix_key=None, ispb="12345678")` com `Beneficiary.bank_account.account_type`.
- Documents: tipo `05`, limites de TXID/mensagem, divergência ACBr/manual e homologação pendente.

- [x] **Step 1: Atualizar uso e matriz**

No trecho Sicredi do README e na matriz, registre tipo `05` por dados bancários, dados obrigatórios, três tipos de conta e homologação pendente. Diferencie-o das chaves 01–04 e não alegue que o escritor ACBr fixado já emite o mesmo layout.

- [x] **Step 2: Registrar resultado real no desenho e plano**

Marque etapas concluídas somente após execução e registre hashes, RED/GREEN, revisões e a decisão manual sobre ACBr, sem declarar homologação.

Na revisão `2784a56` do ACBr, `PixMensagem` ocupa 68–91 logo após um TXID de 35 posições. O Python monta e valida ali o CPF/CNPJ, o ISPB e o tipo de conta exigidos pelo guia. A homologação aguarda uma remessa aceita pelo convênio e a confirmação das versões de arquivo e lote (`082/042` geradas, `089/045` no perfil do guia).

- [x] **Step 3: Verificar documentação e commit**

Run: `git diff --check` e `C:\\anaconda3\\python.exe -m pytest -q tests\\test_pagfor_sicredi.py -W error -p no:cacheprovider`

`git diff --check` passou sem apontamentos e os 71 testes do Sicredi passaram. A conferência documental cobriu o uso no README, as posições e fontes na matriz e a rastreabilidade no desenho e no plano.

```powershell
git add README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-11-sicredi-pix-banking-data-design.md docs/superpowers/plans/2026-12-11-sicredi-pix-banking-data.md
git commit -m "docs: documenta Pix Sicredi por dados bancários"
```

## Self-review

- A Task 1 cobre entrada, A/B, compatibilidade, totalização e falhas atômicas.
- A Task 2 documenta o contrato público criado pela Task 1 e registra sua rastreabilidade.
- Cada item de Review Focus recebe teste na Task 1.
- Nenhum outro banco passa a aceitar `pix_key=None` por esta mudança.
