# Alteração de valor SISPAG Itaú (`517`) — plano de implementação

**Objetivo:** gerar a manutenção SISPAG de alteração de valor (`517`) para
todas as formas que a manutenção Itaú já aceita.

**Arquitetura:** estender o comando imutável `ItauScheduleInstruction` com
um valor opcional, tornar as posições de valor declarativas em
`_ScheduleLayout` e continuar reutilizando o escritor de detalhes, a
validação CNAB e a montagem de trailers existentes. O valor de manutenção
não participa dos totais financeiros do lote.

**Especificação:**
`docs/superpowers/specs/2026-12-15-itau-change-amount-517-design.md`

## Restrições globais

- A API pública usa `action="change_amount"`, nunca o código cru `"517"`.
- `new_payment_amount` é acrescentado depois de `new_payment_date` e deve
  ser um `Decimal` positivo, finito, com exatamente centavos inteiros.
- `517` aceita somente valor; `519`, somente data; `999`, nenhum deles.
- Os campos não obrigatórios continuam respeitando a picture do manual.
- Os 16 formatos já cobertos devem ser serializados com os offsets do design.
- O trailer financeiro fica zerado para lotes de manutenção, inclusive `517`,
  mas a quantidade física de detalhes deve permanecer correta.
- `21` e `26` continuam rejeitados; não ampliar para retorno, baixa, outros
  bancos ou novas variantes Pix.
- A documentação deve exigir homologação Itaú, em especial para formas Pix.

## Foco da revisão

- Garantir que o novo campo foi acrescentado ao fim da dataclass e não muda
  chamadas posicionais existentes.
- Conferir todos os offsets, especialmente os 14 dígitos dos segmentos N.
- Um valor inválido na segunda instrução deve falhar atomically e manter a
  referência correta.
- O `517` pode coexistir no mesmo lote com `519` e `999` da mesma forma; os
  três devem manter os totais financeiros zerados.
- `cancel` e `reschedule` devem preservar exatamente a saída anterior.

---

### Task 1 — modelo, serialização e testes posicionais

**Arquivos:**

- Modificar: `src/pagfor/models.py`
- Modificar: `src/pagfor/_itau_manutencao.py`
- Modificar: `tests/test_pagfor_itau_schedule.py`

**Produz:** `ItauScheduleInstruction.action="change_amount"`, o campo
`new_payment_amount` e os detalhes `517` validados.

**Offsets vinculantes:** A `01/03/41/45` usa 120–134 (15); J `30/31/47`,
153–167 (15); O `13/19`, 122–136 (15); N GPS `17`, 86–99 (14); N
DARF `16` e DARF Simples `18`, 106–119 (14); N GARE-SP ICMS `22`,
125–138 (14); N IPVA `25` e DPVAT `27`, 95–108 (14); N FGTS `35`,
152–165 (14). O Nosso Número é A.135–149 e J/N/O.216–230.

1. Escrever testes que falham para cada uma das 16 formas: movimento `517`,
   Nosso Número, offset/largura do valor e campos restantes idênticos a um
   `999` do mesmo número, exceto movimento e valor.
2. Testar um lote homogêneo com `517`, `519` e `999`, verificando contagem
   física e trailers financeiros zerados.
3. Testar ausência e tipos/valores inválidos: zero, negativo, fração de
   centavo, `int`, `float`, string, `NaN`, infinito e estouro de 15/14
   posições; incluir erro no segundo item para confirmar atomicidade e
   referência.
4. Executar o teste novo para confirmar RED.
5. Acrescentar o campo ao fim da dataclass, os offsets declarativos por
   forma e a serialização com `_cents(..., integer_digits=largura - 2)`.
   Rejeitar campos incompatíveis das outras ações sem alterar seus bytes.
6. Executar:

   ```powershell
   C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_pagfor_itau_schedule.py
   ```

7. Fazer commit somente desses três arquivos:

   ```powershell
   git add src/pagfor/models.py src/pagfor/_itau_manutencao.py tests/test_pagfor_itau_schedule.py
   git commit -m "feat(pagfor): altera valor agendado no Itau"
   ```

### Task 2 — exemplo e documentação pública

**Arquivos:**

- Modificar: `src/pagfor/_itau_manutencao.py`
- Modificar: `examples/generate_pagfor_itau.py`
- Modificar: `tests/test_example_pagfor_itau.py`
- Modificar: `README.md`
- Modificar: `docs/pagfor-cobertura.md`

**Consome:** a API `change_amount` da Tarefa 1.

**Produz:** exemplo executável e documentação atualizada, sem sugerir que a
homologação já ocorreu.

1. Criar teste RED para `--alterar-valor`, que gera uma remessa A/`517` com
   valor de exemplo e trailer financeiro zerado.
2. Acrescentar a opção ao exemplo, usando um Nosso Número fictício e
   `Decimal("125.50")`.
3. Atualizar a docstring interna da manutenção para listar `517`, `519` e
   `999`.
4. Atualizar README e a matriz de cobertura: listar `517`, explicar
   `new_payment_amount`, os campos exclusivos por ação, offsets/totais e a
   exigência de homologação, especialmente para Pix.
5. Executar:

   ```powershell
   C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider tests/test_example_pagfor_itau.py tests/test_pagfor_itau_schedule.py
   ```

6. Fazer commit dos arquivos públicos, inclusive este design e plano:

   ```powershell
   git add src/pagfor/_itau_manutencao.py examples/generate_pagfor_itau.py tests/test_example_pagfor_itau.py README.md docs/pagfor-cobertura.md docs/superpowers/specs/2026-12-15-itau-change-amount-517-design.md docs/superpowers/plans/2026-12-15-itau-change-amount-517.md
   git commit -m "docs(pagfor): documenta alteracao de valor Itau"
   ```

## Pré-voo de conflitos

| Tarefas | Produção/consumo compartilhado | Resultado e regra |
| --- | --- | --- |
| 1 e 2 | Tarefa 1 produz `change_amount`; Tarefa 2 o usa no exemplo e na documentação. | Executar em ordem. A Tarefa 2 não modifica os três arquivos de produção/teste da Tarefa 1. |
| 1 | Modelo, layout e testes usam o mesmo contrato. | Compatível: os testes definem o campo no fim, a ação semântica e os offsets exigidos pelo design. |
| 2 | Exemplo, teste e documentação usam a API da Tarefa 1. | Compatível: o teste exige somente a saída pública; os textos mantêm homologação pendente. |

Não há duplicação mandatória nem conflito entre as restrições do plano e o
design. Esta tabela deve ser copiada para o ledger antes da execução e
atualizada somente se surgir uma divergência real.

## Encerramento

Depois das tarefas: revisão independente, suíte completa, integração
fast-forward em `master`, nova suíte completa em `master`, push e conferência
de `origin/master`. Nenhuma conclusão substitui a homologação do convênio
Itaú.
