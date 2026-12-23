# PagFor — Pix Santander B05 por ISPB

## Intenção

Cobrir a rota oficial Santander de Pix por dados bancários (`B05`) quando a
instituição de destino é identificada por ISPB, e não por COMPE.

## Contrato

`PixTransferPayment` com `pix_key=None`, `Beneficiary` e `ispb` de oito
dígitos usa a rota ISPB somente se `BankAccount.bank_code="000"`:

| Campo | B05 por COMPE | B05 por ISPB |
| --- | --- | --- |
| A.18--20, câmara | `009` | `009` |
| A.21--23, banco | COMPE diferente de zero | `000` |
| A.24--43 | agência, conta e DVs | agência, conta e DVs |
| B.233--240 | `00000000` | ISPB |

O `000` só é aceito com ISPB; ISPB com COMPE diferente de zero é recusado.
O ISPB pode ser qualquer sequência numérica de oito posições, inclusive
`00000000`. A regra não usa `888`: o Santander a reserva para TED via ISPB,
enquanto B05 é Pix e permanece na câmara `009`.

Conta corrente, poupança e conta de pagamento reutilizam o B05 atual. A conta
de pagamento continua exigindo C e `payment_account_number`; não há baixa
automática de Pix no retorno.

## Fora de escopo

- Pix por chave só por ISPB.
- TED por ISPB, alterações, bloqueio ou desbloqueio de Pix B05/ISPB.
- Aceite, transmissão e homologação Santander.

## Evidência e verificação

As notas G032/G035 do [manual Santander v11.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=47)
determinam A.24--43 e B.233--240 quando B05 usa ISPB. G014/G030 reserva a
câmara `888` para TED. Os testes cobrem COMPE sem regressão, ISPB normal e
zero, poupança, conta de pagamento/C e erros de combinação.
