# Mensagem para pagamentos em conta no Banco do Brasil

`BBAccountMessagePayment` envolve o pagamento e informa uma mensagem em `message`, gravada na informação 2 do segmento A, posições 178–217. A API aceita pagamentos em conta, `BBTedPayment`, `AcbrSupplierSegmentBPayment`, `BBRetentionPayment` e `BBAccountScheduleCancellation`; os complementos B/C continuam após o A e o valor do lote não muda. A mensagem também pode ser usada em folha e sua exclusão.

```python
from pagfor import BBAccountMessagePayment, PagForGenerator

# pagamento e remessa já contêm os dados da transferência.
item = BBAccountMessagePayment(pagamento, "PAGAMENTO CONTRATO 42")
# Inclua item em PaymentRemittance.payments e use PagForGenerator().generate(remessa).
```

O texto preserva a grafia ASCII imprimível e ocupa até 40 posições. O BB interpreta `11` nas duas primeiras posições como crédito em poupança: para evitar essa troca, mensagens de outras modalidades não podem começar por `11`. Na poupança interna o indicador é preservado e a mensagem ocupa as 38 posições restantes. Pix e depósito judicial não aceitam o wrapper: ambos usam campos próprios ou exigem confirmação de leiaute. A mensagem não altera a identificação do agendamento. Confirme a impressão e a aceitação do texto em cada modalidade, inclusive poupança, com o convênio antes da produção.

Nos retornos em conta, `raw_information` preserva as 40 posições recebidas, sem interpretar o conteúdo nem alterar a baixa. O manual não garante que o banco devolva a mensagem enviada.

[Manual BB, campo 24.3A](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9) · [Escritor ACBr, Informacao2](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L250-L330) · [Testes](../tests/test_pagfor_bb_account_message.py)
