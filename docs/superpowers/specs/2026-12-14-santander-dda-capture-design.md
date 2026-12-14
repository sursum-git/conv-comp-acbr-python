# Captura DDA Santander — desenho técnico

## Objetivo

Ler o retorno de captura de títulos DDA do Santander no lote `I/03/020`,
expondo os segmentos `G`, `H` e `Y53` para conferência pelo chamador. A
leitura não cria pagamento, não agenda título e nunca produz baixa automática.

## Contexto

Os leitores Santander existentes tratam retornos financeiros de conta,
boletos, tributos e arrecadação. O DDA é outro produto: usa lote de informação
`I/03/020` e o seu `Y53` não é o `J53` que relaciona pagador e agregador no
pagamento de boleto. Portanto, estender o leitor `J/J52` misturaria duas
semânticas incompatíveis.

O manual Santander YLEC_2403 v11.7 (junho de 2026) define a captura no item
3.7: `G` obrigatório, `H` como opcional no detalhe embora obrigatório na tabela
de composição, e `Y53` opcional. Até existirem arquivos homologados, o leitor
aceitará `G`, `G/H`, `G/Y53` e `G/H/Y53`; sempre exige `G` primeiro.

Fonte: [Manual Santander, captura DDA](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=35).

## Decisão

Criar `santander_dda_return.py`, com a API pública:

```python
parse_santander_dda_return(content: bytes) -> SantanderDdaReturn
```

O resultado preservará:

- metadados de arquivo, lote e origem da empresa;
- campos de `G`, incluindo movimento/evento, cedente, código de barras, datas
  brutas e convertidas, moeda, valor e condições de cobrança;
- complemento `H` quando presente;
- regra de pagamento `Y53` quando presente;
- linhas físicas brutas de cada título.

Datas especiais `11111111` (à vista) e `99999999` (contra-apresentação) ficam
visíveis em seus campos brutos mesmo quando não houver uma data Python válida.
Valores em Real são convertidos para `Decimal` com duas casas; os de moeda
variável usam cinco casas, como define C005. Os campos brutos e a quantidade de
moeda também permanecem disponíveis.

O parser reutilizará a leitura física CNAB 240, contagens de arquivo/lote,
sequência de detalhes e envelope Santander. Não reutilizará regras de
liquidação, totalização de pagamentos nem deduplicação de Nosso Número: um
título DDA pode reaparecer em eventos distintos e isso é evidência útil.

## Validações

- arquivo Santander `033`, retorno, versão `060`, registros de 240 bytes e
  trailer de arquivo coerente;
- lote `I/03/020`, cabeçalho e trailer com preenchimentos previstos;
- detalhes em sequência física contínua e apenas nas ordens admitidas;
- `Y` somente quando o identificador opcional for `53` e suas 185 posições
  finais forem zeros;
- trailer do lote com quantidade, total e quantidade de moeda coerentes.

O leitor preserva movimentos e títulos repetidos; ele rejeita somente estrutura
ou controles físicos incompatíveis. Não aceita `production`, pois não existe
ramo de liquidação nesta API.

## Fora de escopo

- envio, agendamento, pagamento ou baixa de títulos DDA;
- normalização genérica de DDA entre bancos antes de haver um segundo leitor de
  captura com semântica comparável;
- alteração do leitor Santander de boletos, do `J53` da Ailos ou de remessas;
- homologação bancária: requer arquivos reais anonimizados e convênio DDA
  habilitado.
