# Pix B05 Santander — conta poupança

## Decisão

O adaptador Santander aceitará Pix por dados bancários quando
`PixTransferPayment.pix_key is None` e o `BankAccount.account_type` do
favorecido for `"03"` (poupança). A modalidade continua a exigir
`Beneficiary` completo, banco COMPE, agência, conta e dígitos.

## Leiaute

O arquivo continua no lote `C/20/45/031`, com câmara `009` e segmentos A/B.

- No A, posições 225–226 recebem `PP`, identificando poupança.
- No B, a forma de iniciação é `05`; posições 128–129 recebem `03` e
  posições 130–226 ficam em branco.
- `message` continua opcional em B.68–127.
- `pix_txid` continua vazio neste perfil; `ispb` continua não suportado;
  conta de pagamento (`"02"`) continua rejeitada porque exige segmento C.
- `account_type=None` e `"01"` continuam o comportamento corrente já
  publicado: B.128–226 em branco.

O manual Santander v11.7 define iniciação `05` para dados bancários, os
tipos `01`, `02` e `03` em G035 e exige C para `02`; o mesmo manual define
`PP` no campo complementar do A para Pix em conta poupança. O ACBr continua
como referência estrutural do par A/B, mas o preenchimento explícito do tipo
`03` segue o leiaute bancário oficial.

## Limites

Não será introduzido segmento C nem rota por ISPB. Não haverá alteração na
serialização de Pix por chave, conta corrente ou QR Code.

## Fontes

- [Manual Santander v11.7 — segmentos A/B Pix](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=14)
- [Manual Santander v11.7 — G032 a G035](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=47)
- [Manual Santander v11.7 — G013B](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43)
