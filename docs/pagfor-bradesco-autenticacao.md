# Pagamento com autenticação Bradesco

`BradescoAuthenticatedPayment` gera o pagamento com autenticação na forma `20`, em lote `237/089/C/20/20/045`. Ele usa os mesmos campos de `BradescoOrderPayment`: identificação do favorecido, dados de destino e câmara informados pelo chamador, data, valor e referência. Endereço, dados documentais, aviso e mensagem são opcionais; o favorecido exige CPF/CNPJ numérico válido.

```python
from decimal import Decimal
from datetime import date
from pagfor import BankAccount, BradescoAuthenticatedPayment, IdentifiedParty

pagamento = BradescoAuthenticatedPayment(
    beneficiary=IdentifiedParty("Favorecido", "52998224725"),
    destination_account=BankAccount("237", "1234", "5", "45678", "9", "2"),
    clearing_house_code="000", payment_date=date(2027, 1, 15),
    amount=Decimal("100.00"), reference="PAG-1",
)
# Informe pagamento em PaymentRemittance.payments e use BradescoPagForGenerator().generate(...).
```

O lote gera A e B; `BradescoRetentionPayment` pode acrescentar C, e `BradescoSegment5Payment` pode acrescentar o segmento 5. Todos contam nos trailers, e somente A compõe o total financeiro. Inclusões de formas diferentes devem ficar em lotes separados. `generate_batches` aceita os lotes validados com o mesmo contexto de arquivo. `BradescoScheduleInstruction` permite solicitar cancelamento, reagendamento, bloqueio ou liberação com o Nosso Número retornado pelo banco; o resultado depende do retorno.

`parse_bradesco_account_return` e `parse_bradesco_return` leem a forma 20 para conferência, sempre sem baixa automática. A implementação reproduz o envelope e os segmentos A/B/C/5 do ACBr; o manual Multipag lista a modalidade no grupo de pagamentos, mas não define os dados específicos do contrato ou como o banco efetiva a autenticação. Confirme esses dados e homologue inclusão, complementos, manutenção e retorno com o Bradesco antes de produção. O exemplo contém dados fictícios.

[Manual Multipag, forma 20 e segmentos A/B](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=17) · [Segmento A da base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L336-L390) · [Segmento B Bradesco](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L177-L235) · [Testes](../tests/test_pagfor_bradesco_authenticated.py)
