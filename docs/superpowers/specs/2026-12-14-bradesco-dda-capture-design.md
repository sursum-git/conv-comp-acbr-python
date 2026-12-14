# Captura DDA Bradesco — desenho técnico

## Objetivo

Ler o retorno de captura de títulos do Bradesco no lote `I/03/022`, expondo
os segmentos `G`, `H` e `Y-03` para conferência. A leitura não cria
pagamento, não agenda título e nunca produz baixa automática.

## Contexto

O Multipag Bradesco separa o Bloqueto Eletrônico (captura de títulos em
cobrança) do retorno financeiro de pagamento de boletos. O leitor atual de
boletos trata o lote `C/20/*/040`; seu `J53` é complemento de pagamento e não
uma captura DDA. Misturar os dois fluxos faria um evento informativo parecer
quitação.

O manual Multipag Bradesco v6 (julho de 2023) define a captura em arquivo
`089`, lote `I/03/022`: `G` obrigatório, `H` opcional e `Y-03` opcional. O
sumário também lista `Y-51`, mas a própria página o restringe a remessa; ele
não será aceito como retorno sem um arquivo homologado que prove o contrário.

Fonte: [Manual Multipag Bradesco, captura de títulos](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=45).

## Decisão

Criar `bradesco_dda_return.py`, com a API pública:

```python
parse_bradesco_dda_return(content: bytes) -> BradescoDdaReturn
```

O resultado preservará:

- metadados de arquivo, lote e empresa convenente;
- os campos do `G`, incluindo evento, beneficiário, código de barras, datas,
  moeda, valor e condições de cobrança;
- o complemento `H`, inclusive Nosso Número, quando presente;
- os dados do pagador no `Y-03`, quando presentes;
- linhas físicas brutas de cada título;
- totais de valor e quantidade de moeda do trailer do lote.

O parser reutilizará a leitura física CNAB 240, contagens e agrupamento de
detalhes, além do envelope Multipag Bradesco. Os tipos públicos permanecem
específicos do Bradesco porque `H` e `Y-03` não têm a mesma semântica dos
complementos Santander. Não serão reutilizadas regras de baixa, deduplicação
ou o modelo financeiro de boletos.

## Validações

- arquivo `237`, retorno, versão `089`, registros de 240 bytes e trailer de
  arquivo coerente;
- lote `I/03/022`, cabeçalho/trailer e preenchimentos reservados previstos;
- detalhes em sequência física contínua, em `G`, `G/H`, `G/Y-03` ou
  `G/H/Y-03`;
- `Y` somente com identificador `03`, movimento `01` e área reservada vazia;
- totais numéricos válidos e conferência do valor quando todos os títulos são
  denominados em Real (`09`).

O leitor preserva títulos repetidos e seus movimentos. Não aceita
`production`, pois captura DDA não é confirmação de pagamento.

## Fora de escopo

- envio, agendamento, pagamento ou baixa de títulos DDA;
- interpretar `J53` de retorno financeiro como captura;
- interpretar `Y-51` em retorno sem evidência homologada;
- normalização prematura entre bancos;
- homologação bancária: requer convênio habilitado e arquivos reais
  anonimizados.
