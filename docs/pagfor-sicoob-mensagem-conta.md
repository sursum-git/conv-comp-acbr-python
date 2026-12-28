# Mensagem em pagamentos em conta Sicoob

`SicoobAccountMessagePayment` acrescenta a informação 2 no segmento A, posições 178–217, a um `AccountPayment` convencional. A mensagem também pode envolver `AcbrSupplierSegmentBPayment` ou `AcbrSupplierSegmentCPayment`: os segmentos B e C e os totais continuam os mesmos. O texto deve ser ASCII imprimível, não vazio e ter até 40 posições; a grafia é preservada.

```python
from pagfor import SicoobAccountMessagePayment, SicoobPagForGenerator

# pagamento e remessa já contêm os dados da transferência.
item = SicoobAccountMessagePayment(pagamento, "Pagamento nota 42")
# Inclua item em PaymentRemittance.payments e use SicoobPagForGenerator().generate(remessa).
```

A opção funciona para crédito em conta e TED, inclusive poupança externa: o indicador `PP` em 225–226 permanece separado. Também pode ser usada em folha convencional e em lote misto via `generate_batches`. Pix e SIAPE não aceitam a mensagem nesta posição, pois usam esses campos para outros dados; o gerador rejeita essas combinações.

O retorno em conta expõe as 40 posições recebidas em `raw_information`, sem garantir que sejam iguais ao texto enviado. A política de baixa não foi alterada: um retorno com informação 2 preenchida continua para conferência, inclusive em produção. Confirme a impressão, o retorno e a aceitação com a cooperativa antes de produção. [Manual Sicoob, segmento A e G031](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=41) · [Writer ACBr, segmento A](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes](../tests/test_pagfor_sicoob_account_message.py)
