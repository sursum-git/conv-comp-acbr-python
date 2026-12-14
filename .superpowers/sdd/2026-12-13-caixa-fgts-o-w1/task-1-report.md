# Relatório — Task 1: FGTS Caixa O + W1

## Alterações entregues

- `CaixaPagForGenerator` aceita lote exclusivo de `FGTSPayment` no perfil `104/080/C/22/11/041`.
- Cada guia gera o par físico O/W1, com sequenciais próprios, máximo lógico de 49.999 guias, contagem física nos trailers e valor financeiro somente do O.
- O W1 é local a `caixa.py`: `W19`, seis espaços em 179–184, tipos Caixa `1 ` (CNPJ) e `4 ` (CEI), identificador FGTS de 16 dígitos com dois DVs módulo 11 e lacre/DV opcionais.
- A validação aceita somente receitas normalizadas `0418` e `0604`, código de barras FGTS segmento `5`/arrecadador `0181`, indicador 6/8, DAC e valor compatíveis. CNPJ é validado pelos DVs; CEI exige 12 dígitos; somente o par vazio tipo/inscrição é aceito.
- O retorno Caixa agora aceita O/W*/Z, preserva W em `raw_w_complements` e nunca marca `is_settled` quando existir W.
- O exemplo ganhou `--fgts`; README e a matriz de cobertura documentam o perfil, os limites e a homologação obrigatória.

## Arquivos alterados

- `src/pagfor/caixa.py`
- `src/pagfor/caixa_concession_return.py`
- `tests/test_pagfor_caixa.py`
- `tests/test_pagfor_caixa_concession_return.py`
- `examples/generate_pagfor_caixa.py`
- `tests/test_example_pagfor_caixa.py`
- `README.md`
- `docs/pagfor-cobertura.md`

## TDD — RED / GREEN

RED observado antes da implementação:

```text
C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py -k fgts -p no:cacheprovider
39 failed, 223 deselected
```

As falhas eram as esperadas: Caixa rejeitava `FGTSPayment`. Depois de incluir o caso O/W/Z no filtro, o envelope também falhou como esperado:

```text
1 failed, 46 deselected
ValueError: segmento 'W' sem O, duplicado ou fora de ordem
```

GREEN final:

```text
C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py -k fgts -p no:cacheprovider
40 passed, 222 deselected
```

## Verificação executada

```text
C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py tests\test_example_pagfor_caixa.py tests\test_pagfor_caixa_concession_return.py tests\test_pagfor_bradesco.py tests\test_pagfor_santander.py tests\test_pagfor_sicoob.py -p no:cacheprovider
867 passed

C:\anaconda3\python.exe -m pytest -q -p no:cacheprovider
3613 passed
```

`git diff --check` também terminou sem saída.

## Auto-revisão

- Não houve alteração em `FGTSPayment`, exports, helper W compartilhado ou adaptadores de outros bancos.
- A largura de referência FGTS (20) foi separada do limite lógico de 49.999 guias; 49.999 guias resultam em 99.998 detalhes físicos.
- Foram testados CNPJ, CEI e inscrição vazia; receitas aceitas/recusadas; barcode de 44/48 posições, segmento, arrecadador, DAC e valor; DVs FGTS; lacres; atomicidade; mistura nas duas ordens; teto; cancelamento recusado; offsets e totais; retorno O/W/Z e regressão O/Z.
- A leitura de retorno localiza Z por segmento, não pela primeira linha complementar, para suportar W repetível.

## Ressalvas

- Homologação Caixa do convênio 0181, campos de contribuinte e retorno real continua obrigatória antes de produção.
- W do retorno é preservado apenas para conferência; seu conteúdo não é interpretado e não autoriza baixa automática.
- Cancelamento/manutenção de FGTS permanece fora do escopo.

## Correção final de revisão

- Corrigida a documentação do retorno: Z é subsequente ao grupo O e seus complementos W, permitindo explicitamente o envelope `O/W*/Z`.
- Adicionado teste positivo com exatamente 49.999 guias FGTS válidas, referências numéricas consecutivas e barcode 0181 válido. Ele confirma 99.998 detalhes, W final na sequência 99.998, trailer de lote `100000` e trailer de arquivo `100002`.
- O teste existente de 50.000 guias rejeitadas foi mantido.

```text
C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py -k fgts_limit -p no:cacheprovider
2 passed, 214 deselected

C:\anaconda3\python.exe -m pytest -q tests\test_pagfor_caixa.py -p no:cacheprovider
216 passed
```
