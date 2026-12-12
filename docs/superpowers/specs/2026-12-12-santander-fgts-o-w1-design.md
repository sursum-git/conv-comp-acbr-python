# FGTS Santander O + W1 — desenho

## Objetivo

Adicionar remessa FGTS ao gerador Santander CNAB 240, emitindo `O` seguido de
`W1` para cada guia. A implementação deve reutilizar o modelo `FGTSPayment`, o
segmento O compartilhado e o serializador W1, sem alterar Itaú, Bradesco ou a
remessa Santander de concessionárias já existente.

## Fonte e decisão de compatibilidade

O [manual Santander V11.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf)
determina, para FGTS 0181, as receitas `0418` e `0604`, detalhe `O/W1`, lote
`C/22/11/010`, receita W1 `000000` e tipo CNPJ `02` (CEI permanece `04`).

O perfil legado do ACBr/projeto usa versão de lote `030` para concessionárias
comuns. Ele será preservado. O novo perfil exclusivo de `FGTSPayment` seguirá
literalmente o manual em `010`; a homologação Santander continua obrigatória.

## Reuso e fronteira

`_fgts_w1_segment` será parametrizado de modo retrocompatível:

```python
def _fgts_w1_segment(
    guide: FGTSPayment,
    sequence: int,
    bank: str,
    *,
    serialized_revenue: str | None = None,
    cnpj_kind: str = "01",
) -> str: ...
```

Sem argumentos novos, mantém exatamente o resultado Bradesco: receita em quatro
posições seguida de dois espaços e CNPJ `01`. Santander passará
`serialized_revenue="000000"` e `cnpj_kind="02"`; para CEI o código continua
`04`.

O segmento O será obtido por `_concession_segment`. A guia Santander exige
`our_number` vazio, como a arrecadação Santander atual. `due_date` e
`concessionaire_name` pertencem ao O; `contributor_name` não é serializado
nesse perfil.

## Regras

- Aceitar somente receitas normalizadas `0418` e `0604` (inclusive entrada
  curta `418` e `604`).
- Rejeitar `0327`, `0337`, `0345` e qualquer outra receita, sem inferir o
  convênio a partir de `Company.agreement_code`.
- Lote homogêneo, serviço `22`, forma `11`, versão `010` e no máximo 49.999
  guias, pois cada uma ocupa dois detalhes físicos.
- Sequências físicas: O=1, W1=2, O=3, W1=4. O trailer conta todos os detalhes,
  mas o total financeiro soma somente O.
- Não incluir manutenção, baixa automática de retorno W/FGTS ou mudanças no
  perfil N9 do Itaú. O retorno W atual segue apenas para conferência.

## Testes e documentação

Cobrir duas guias (CNPJ e CEI), offsets W1, receitas válidas/inválidas,
`our_number`, atomicidade, mistura de modalidades, limite, trailers e
regressão byte a byte do padrão Bradesco. Atualizar exemplo `--fgts`, README e
matriz de cobertura, deixando explícita a homologação.
