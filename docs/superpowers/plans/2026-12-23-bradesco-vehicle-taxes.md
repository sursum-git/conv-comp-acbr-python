# Bradesco Vehicle Taxes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Emitir e ler estruturalmente IPVA, DPVAT e licenciamento Bradesco N5--N7 sem inferir aceite ou baixa automática.

**Architecture:** Um perfil opt-in conecta o serializador N5--N7 de 240 posições já compartilhado ao envelope Multipag Bradesco. O leitor tributário local reutiliza o decoder veicular compartilhado e preserva os complementos físicos existentes, bloqueando baixa para essas formas.

**Tech Stack:** Python 3, dataclasses, Decimal, pytest, CNAB 240.

**Spec:** `docs/superpowers/specs/2026-12-23-bradesco-vehicle-taxes-design.md`

## Global Constraints

- Aceitar o perfil somente como `tax_profile="febraban_compatibility"`.
- Usar exclusivamente `237/089/C/22/<25|27|26>/012`, com indicador de débito `01`.
- Exigir lote homogêneo de uma das três guias e detalhes de 240 posições.
- Não emitir B, W ou 5, não habilitar manutenção e não combinar com DARJ/DDA.
- N5--N7 no retorno permanecem em conferência, inclusive em produção.
- Preservar os caminhos Bradesco existentes sem mudança de bytes quando o perfil é omitido.

## Review Focus

- N7 desloca o novo RENAVAM uma posição por causa da retirada de CRLV; o teste cobre 163 e 164--175.
- O lote precisa usar a forma correta para cada classe e versão `012`, sem aceitar misturas.
- O perfil corrige o comprimento para 240; um detalhe de 239 posições deve ser impossível.
- N5--N7 com Z válido não podem ativar `is_settled`.
- O perfil não pode contornar as exclusões de B/W/5, manutenção, DDA ou DARJ.

---

### Task 1: Remessa Bradesco N5--N7

**Files:**
- Modify: `src/pagfor/bradesco.py`
- Create: `tests/test_pagfor_bradesco_vehicle_taxes.py`

**Interfaces:**
- Consumes: `_acbr_vehicle_tax_batch_details(payments, "237", identifier, ...)`.
- Produces: `BradescoPagForGenerator.generate(..., tax_profile="febraban_compatibility")` e a mesma opção em `generate_batches(...)`.

- [x] **Step 1: Escrever testes falhos da remessa**

Criar IPVA, DPVAT e licenciamento literais e afirmar os envelopes, os
offsets N5--N7, a largura 240, o indicador `01`, trailers e total. Cobrir
lote misto e ausência/perfil inválido.

- [x] **Step 2: Executar para confirmar a falha**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_vehicle_taxes.py -q`

Expected: FAIL porque `generate()` ainda não recebe `tax_profile` nem rota N5--N7.

- [x] **Step 3: Implementar o perfil de remessa**

Importar os modelos e o serializador compartilhado em `bradesco.py`. Criar
um resolvedor explícito, validar guias exclusivas, identificadores e limites,
emitir o header/lote `C/22/<forma>/012`, e selecionar o builder equivalente
em multilote. Rejeitar combinação com DARJ e DDA.

- [x] **Step 4: Executar a regressão focal**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_vehicle_taxes.py tests/test_pagfor_bradesco.py -q`

Expected: PASS.

### Task 2: Retorno estrutural N5--N7

**Files:**
- Modify: `src/pagfor/bradesco_tax_return.py`
- Modify: `tests/test_pagfor_bradesco_vehicle_taxes.py`

**Interfaces:**
- Consumes: `read_acbr_vehicle_tax_guide(row, form, factory, vehicle_factory)`.
- Produces: `BradescoTaxReturnGuide.vehicle` e aceitação das formas 25, 26 e 27 em `parse_bradesco_tax_return()`.

- [x] **Step 1: Escrever testes falhos do retorno**

Montar retornos sintéticos N5--N7 com Z, verificar campos do veículo e
`is_settled is False`; cobrir divergência entre forma no N e no header.

- [x] **Step 2: Executar para confirmar a falha**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_vehicle_taxes.py -q`

Expected: FAIL porque o parser rejeita as formas 25--27.

- [x] **Step 3: Implementar a leitura sem baixa**

Adicionar o objeto veicular Bradesco, acionar o decoder compartilhado para
N5--N7 e impedir que essas formas alcancem `_guide_matches`. Rejeitar forma
divergente antes de expor o pagamento.

- [x] **Step 4: Executar a regressão dos retornos**

Run: `python -m pytest -p no:cacheprovider tests/test_pagfor_bradesco_vehicle_taxes.py tests/test_pagfor_bradesco_tax_return.py -q`

Expected: PASS.

### Task 3: Documentação, revisão e publicação

**Files:**
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `docs/superpowers/specs/2026-12-23-bradesco-vehicle-taxes-design.md`
- Modify: `docs/superpowers/plans/2026-12-23-bradesco-vehicle-taxes.md`

**Interfaces:**
- Consumes: a API e os limites entregues nas Tasks 1 e 2.
- Produces: cobertura N5--N7 Bradesco rastreável e instruções de uso que não prometem homologação.

- [x] **Step 1: Documentar perfil, exemplo e limites**

Adicionar uso de `tax_profile="febraban_compatibility"`, envelopes, retorno
estrutural e exigência de homologação; trocar os três F Bradesco por
cobertura implementada com aceite pendente. Adicionar ao exemplo as três
opções veiculares e testar os arquivos gerados.

- [x] **Step 2: Executar suíte completa**

Run: `python -m pytest -p no:cacheprovider -q`

Expected: PASS sem falhas.

- [x] **Step 3: Solicitar revisão independente**

Revisar especificamente offsets N7, envelopes, exclusões de fluxo e a
ausência de baixa automática.

- [x] **Step 4: Commit, integrar e publicar**

```powershell
git add src/pagfor/bradesco.py src/pagfor/bradesco_tax_return.py tests/test_pagfor_bradesco_vehicle_taxes.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-23-bradesco-vehicle-taxes-design.md docs/superpowers/plans/2026-12-23-bradesco-vehicle-taxes.md
git commit -m "feat(pagfor): adiciona tributos veiculares bradesco"
```

Fazer fast-forward para `master`, `git push origin master` e confirmar o SHA
remoto.
