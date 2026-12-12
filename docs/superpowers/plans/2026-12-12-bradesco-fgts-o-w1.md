# Bradesco FGTS O + W1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar guias de FGTS Bradesco no CNAB 240 Multipag com O seguido de W1, mantendo a compatibilidade do modelo com Itaú.

**Architecture:** Um serializador pequeno e reutilizável escreve exclusivamente o W1 FGTS de 240 posições. O adaptador Bradesco converte a guia no O já compartilhado, aplica as receitas contratualmente documentadas e contabiliza duas linhas físicas por pagamento sem duplicar o valor.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-12-bradesco-fgts-o-w1-design.md`

## Global Constraints

- Escrever testes falhos antes de qualquer código de produção e registrar a execução RED/GREEN.
- Preservar construtores posicionais de `FGTSPayment`: novos campos opcionais entram somente ao final.
- Todo registro CNAB deve ter exatamente 240 caracteres ASCII.
- A remessa Bradesco aceita uma única modalidade por lote; FGTS não ganha manutenção nem leitor/baixa de retorno.
- O W1 tem sequencial físico próprio e entra na contagem dos trailers; o valor financeiro é somado somente pelo O.
- O lote suporta no máximo 49.999 guias FGTS.
- Não modificar `_concession_segment`; reutilizá-lo para o O.
- Não adicionar dependências externas.

## Review Focus

- Receita com três dígitos deve ser normalizada como `0418  `, e não rejeitada nem serializada sem zero — cobrir no teste posicional da tarefa 1.
- Uma guia CEI deve ocupar W1 com tipo `04`, 12 dígitos completados para 14 — cobrir no teste posicional da tarefa 1.
- Duas guias não podem dobrar o total financeiro apesar de produzirem quatro detalhes físicos — cobrir no teste de trailers da tarefa 1.
- A 50.000ª guia deve falhar antes de gerar arquivo, enquanto 49.999 ainda percorrem a validação do primeiro pagamento — cobrir no teste de limite da tarefa 1.
- O caminho Itaú de `FGTSPayment` não pode sofrer regressão com os novos campos opcionais — executar `tests/test_pagfor_itau_tributos.py` na tarefa 1.

---

### Task 1: Remessa FGTS Bradesco O + W1

**Files:**
- Create: `src/pagfor/_cnab240_fgts.py`
- Modify: `src/pagfor/models.py`
- Modify: `src/pagfor/bradesco.py`
- Modify: `tests/test_pagfor_bradesco.py`
- Modify: `examples/generate_pagfor_bradesco.py`
- Modify: `tests/test_example_pagfor_bradesco.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`
- Test: `tests/test_pagfor_bradesco.py`

**Interfaces:**
- Consumes: `FGTSPayment`, `_concession_segment(payment, sequence, bank)`, `_record`, `_digits` and `BradescoPagForGenerator`.
- Produces: `_fgts_w1_segment(guide: FGTSPayment, sequence: int, bank: str) -> str`; Bradesco aceita lote exclusivo de `FGTSPayment` com O+W1.

- [ ] **Step 1: Write the failing positional and validation tests**

Adicionar uma fixture de FGTS com CNPJ, receita `"418"`, vencimento e
arrecadador padrão, e uma segunda guia CEI de receita `"345"`. Verificar O
nas sequências `00001`/`00003`, W1 nas `00002`/`00004`, prefixo W1
`23700013{sequência}W19`, 160 espaços em 17–176, `01` em 177–178, receitas
`"0418  "`/`"0345  "`, CNPJ `01`/14 e CEI `04`/12→14, identificador/lacre/DV,
13 espaços finais, lote `C/22/11/012`, seis detalhes físicos no trailer e
uma única soma de cada valor. Cobrir receitas fora de `0418`, `0604`, `0327`,
`0337`, `0345`, tipo/documento do contribuinte, O inválido, identificador,
lacre, dígito, misturas, manutenção e limite de 49.999 guias.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_pagfor_bradesco.py -q`

Expected: FAIL porque `FGTSPayment` ainda não é aceito pelo gerador Bradesco.

- [ ] **Step 3: Extend the model and implement the shared W1 writer**

Acrescentar `due_date: date | None = None` e
`concessionaire_name: str = "CAIXA ECONOMICA FEDERAL"` ao fim de
`FGTSPayment`. Implementar
`_fgts_w1_segment(guide: FGTSPayment, sequence: int, bank: str) -> str` em
`_cnab240_fgts.py`: banco+`0001`+`3`+sequência de cinco dígitos+`W19`+160
espaços+`01`+receita de quatro dígitos e dois espaços+tipo de dois
dígitos+inscrição de 14+identificador de 16+lacre de 9+DV de 2+13 espaços.
Mapear CNPJ para `01` e 14 dígitos, CEI para `04` e 12 dígitos completados a
14; usar `_digits`, `_identifier` e `_record`.

- [ ] **Step 4: Integrate the Bradesco adapter**

Normalizar `revenue_code` com `_digits(..., 4, "revenue_code")` e aceitar
somente `0418`, `0604`, `0327`, `0337`, `0345`. Adaptar a guia para
`ConcessionPayment` e chamar `_concession_segment(..., "237")` para O;
acrescentar W1 com `sequence + 1`, somar somente os centavos do O, usar
`C/22/11/012` e limitar a 49.999 guias. Manter manutenção explicitamente não
suportada para FGTS.

- [ ] **Step 5: Run focused tests to verify they pass**

Run: `pytest tests/test_pagfor_bradesco.py -q`

Expected: PASS.

- [ ] **Step 6: Document and demonstrate the supported operation**

Adicionar `--fgts` ao exemplo Bradesco com dados fictícios válidos. Atualizar README e cobertura para diferenciar O isolado de FGTS O+W1 Bradesco, registrar receitas aceitas, dados obrigatórios, limite, ausência de manutenção/retorno e homologação.

- [ ] **Step 7: Verify the full affected surface**

Run: `pytest tests/test_pagfor_bradesco.py tests/test_example_pagfor_bradesco.py tests/test_pagfor_itau_tributos.py -q`

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add src/pagfor/_cnab240_fgts.py src/pagfor/models.py src/pagfor/bradesco.py tests/test_pagfor_bradesco.py examples/generate_pagfor_bradesco.py tests/test_example_pagfor_bradesco.py README.md docs/pagfor-cobertura.md
git commit -m "feat(pagfor): adiciona FGTS O W1 Bradesco"
```

## Self-review

- A especificação inteira é atendida pela tarefa 1: modelo, W1, adaptador,
  limites, testes, exemplo e documentação.
- As interfaces usam os mesmos tipos e nomes definidos pela tarefa.
- Os cinco riscos de uso foram associados a testes na tarefa.
- Não há mudança de manutenção, retorno ou de serializador O compartilhado;
  isso evita ampliar o escopo para bancos não homologados.
