# Sicoob FGTS O + W1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gerar remessas Sicoob FGTS CNAB 240 em pares O+W1 documentados pelo
guia v3.3 e pelo escritor ACBr.

**Architecture:** Criar um ramo exclusivo de `FGTSPayment` em `sicoob.py`.
Ele reutiliza a validação do O comum e o W1 comum, aplicando somente a exceção
Sicoob de deixar G013 vazio. Nenhum modelo ou serializador compartilhado muda.

**Tech Stack:** Python 3, dataclasses, pytest, biblioteca padrão.

**Spec:** `docs/superpowers/specs/2026-12-12-sicoob-fgts-o-w1-design.md`

## Global Constraints

- Não alterar modelos, exports, parser de retorno, Bradesco ou Santander.
- Não alterar `_fgts_w1_segment` nem `_concession_segment` compartilhados.
- Perfil FGTS Sicoob: banco `756`, arquivo `087`, lote `C/22/11/012`, débito
  `01`; apenas `0418`, `0604`, `0327`, `0337`, `0345`.
- G013/O posições 62–91 deve ser 30 espaços para FGTS, mesmo com
  `concessionaire_name` preenchido no modelo.
- W1 usa o perfil padrão do helper: receita em quatro posições mais dois
  espaços, CNPJ `01`, CEI `04` e documento CEI zerado à esquerda.
- FGTS é lote exclusivo, máximo 49.999 guias, dois detalhes por guia e total
  financeiro apenas O. Homologação Sicoob é obrigatória antes de produção.

## Review Focus

- Receita normalizada curta e completa deve selecionar o mesmo W1; testar as
  cinco receitas permitidas e receitas vizinhas rejeitadas.
- `concessionaire_name` vazio, preenchido ou excessivo não pode influenciar o
  O FGTS; testar 30 espaços em G013 sem validar esse campo.
- CNPJ/CEI devem ocupar exatamente as posições 185–200; testar CEI de 12
  dígitos e falhas de comprimento/tipo.
- Um lote misto ou a guia inválida posterior não pode retornar conteúdo
  parcial; testar as duas ordens e referência no diagnóstico.
- Os limites físicos devem contar W1 e os trailers, mas não duplicar valores;
  testar duas guias e limite lógico de 49.999/50.000.

---

### Task 1: Implementar FGTS Sicoob O+W1, exemplo e documentação

**Files:**
- Modify: `src/pagfor/sicoob.py`
- Modify: `tests/test_pagfor_sicoob.py`
- Modify: `examples/generate_pagfor_sicoob.py`
- Modify: `tests/test_example_pagfor_sicoob.py`
- Modify: `README.md`
- Modify: `docs/pagfor-cobertura.md`

**Interfaces:**
- Consumes: `FGTSPayment`, `_concession_segment(payment, sequence, bank)`,
  `_fgts_w1_segment(payment, sequence, bank)` and `_finish_transfer_file`.
- Produces: `SicoobPagForGenerator.generate()` accepts an exclusive tuple of
  `FGTSPayment` and emits O/W1 details in `C/22/11/012`.

- [ ] Escrever testes vermelhos em `tests/test_pagfor_sicoob.py` com duas
  guias (`0418` CNPJ e `604` CEI). Fixar header/batch, O/W1/O/W1 nas sequências
  1–4, G013 em branco, W1 nas posições 177–227, trailers físicos e total de
  O apenas.
- [ ] Cobrir as cinco receitas normalizadas permitidas, receitas proibidas,
  campos O/W1 inválidos, `concessionaire_name` ignorado, atomicidade, lote
  exclusivo contra conta/Pix/boleto/O/GPS/DARF e limite 49.999/50.000.
- [ ] Executar o teste vermelho:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py -k fgts -p no:cacheprovider`
  e registrar a falha por `FGTSPayment` não reconhecido.
- [ ] Criar em `sicoob.py` um helper local para o par O/W1. Validar a receita,
  construir um `ConcessionPayment` temporário apenas para validar/serializar O,
  trocar localmente `O[61:91]` por 30 espaços e chamar
  `_fgts_w1_segment(payment, sequence + 1, "756")`. Retornar os dois detalhes
  e os centavos uma única vez.
- [ ] Integrar o ramo no `_build`: detectar lote FGTS, limitar 49.999, exigir
  homogeneidade, incluir os dois detalhes e selecionar serviço `22`, forma
  `11`, versão `012` e débito `01`, preservando O comum, tributos e demais
  modalidades.
- [ ] Executar o teste verde:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py -k fgts -p no:cacheprovider`.
- [ ] Adicionar `--fgts` ao exemplo, testar o CLI com segmentos `OW`, e
  atualizar README/matriz com receitas, G013 vazio, limites, retorno manual e
  obrigatoriedade de homologação.
- [ ] Executar regressão dirigida:
  `C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_sicoob.py tests\test_example_pagfor_sicoob.py tests\test_pagfor_sicoob_concession_return.py tests\test_pagfor_bradesco.py tests\test_pagfor_santander.py -p no:cacheprovider`.
- [ ] Executar auto-revisão, gravar relatório em `.superpowers/sdd/` com
  arquivos/testes/ressalvas e criar um commit único:
  `feat(pagfor): adiciona FGTS Sicoob O W1`.
