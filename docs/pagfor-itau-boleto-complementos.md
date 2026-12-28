# Boleto Itaú com demonstrativo

`ItauBoletoSegmentBPayment` envolve um `BoletoPayment` convencional, um `PostalAddress` do favorecido e, opcionalmente, e-mail e uma tupla de `ItauInvoice`. A saída é J, J52, B e um C por fatura, todos com o mesmo sequencial lógico do boleto. O B usa o CPF/CNPJ do beneficiário já informado no boleto. O arquivo e o lote contam registros físicos; o total financeiro conta cada boleto uma vez. O manual exige que os valores das faturas totalizem o valor pago; cabe à integração conferir a conciliação, pois ela não é automática.

```python
from decimal import Decimal
from pagfor import ItauBoletoSegmentBPayment, ItauInvoice, PostalAddress

# boleto é uma instância BoletoPayment já preenchida
endereco = PostalAddress("Rua Um", "12", "São Paulo", "01001000", "SP")
fatura = ItauInvoice("FAT-1", boleto.due_date, boleto.payment_amount)
item = ItauBoletoSegmentBPayment(boleto, endereco, "fiscal@example.com", (fatura,))
# Passe item em PaymentRemittance.payments e chame ItauPagForGenerator().generate(...).
```

O demonstrativo é serviço sujeito a contratação. QR Pix não é aceito neste wrapper, pois a tabela específica de B foi identificada para títulos convencionais. O envio de C, o cálculo líquido das faturas e o retorno exigem homologação com o Itaú antes do uso em produção. As operações de manutenção continuam usando `ItauScheduleInstruction`, sem esse wrapper. [Manual SISPAG, J/B/C e demonstrativo](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=34) · [Sequencial dos complementos](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=56)
