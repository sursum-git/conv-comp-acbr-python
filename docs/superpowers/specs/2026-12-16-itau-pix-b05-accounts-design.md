# Pix Itaú B05 — Conta de Pagamento e Poupança

## Objetivo

Estender o Pix Itaú por dados bancários (`pix_key=None`, segmento B05) para
conta de pagamento e conta-poupança, preservando a rota corrente existente.

## Regras confirmadas

No Pix pela câmara `009`, A.113--114 identifica `01` para conta corrente,
`PG` para conta de pagamento e `03` para poupança. Para conta de pagamento,
A.24--43 recebe obrigatoriamente os 20 dígitos da conta de pagamento. O
manual exige dados bancários para essas três modalidades.

## API Python

- `BankAccount.account_type="01"`: rota corrente existente.
- `BankAccount.account_type="02"`: serializa `PG`; exige
  `payment_account_number` com exatamente 20 dígitos.
- `BankAccount.account_type="03"`: serializa `03`; usa banco, agência, conta
  e DVs existentes.

## Fora de escopo

- ISPB, Pix por chave, segmento C, retorno e baixa automática.
- Aceite/homologação do convênio Itaú.
- Aceitar `"PG"` como valor público de `account_type`.

## Invariantes

- B05 mantém inscrição, TXID/mensagem e reservas já publicadas.
- `payment_account_number` é rejeitado em conta corrente e poupança para não
  descartar dados silenciosamente.
- Lote misto ou item inválido continua sem conteúdo parcial.
