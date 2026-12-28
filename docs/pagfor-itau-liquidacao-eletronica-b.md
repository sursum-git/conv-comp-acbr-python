# Identificação complementar da liquidação eletrônica Itaú

Para incluir endereço e e-mail do favorecido na forma `32`, envolva o `ItauElectronicInvoicePayment` em `ItauAccountSegmentBPayment`. A remessa gera A seguido de B com o mesmo sequencial lógico. O CPF/CNPJ do B é o do favorecido do pagamento; o total financeiro conta o pagamento uma vez. A opção `notice` deve permanecer `"0"`.

```python
from pagfor import ItauAccountSegmentBPayment, PostalAddress

# pagamento é um ItauElectronicInvoicePayment já preenchido.
endereco = PostalAddress("Rua Um", "12", "São Paulo", "01001000", "SP")
item = ItauAccountSegmentBPayment(pagamento, endereco, "financeiro@example.com")
# Informe item em PaymentRemittance.payments e chame ItauPagForGenerator().generate(...).
```

O B identifica como CNPJ um documento iniciado por cinco zeros, conforme a nota 15 do SISPAG. Sem B, esse CNPJ continua sendo recusado. A manutenção permanece na API `ItauScheduleInstruction`, sem o wrapper. O aceite de B na forma 32 e a utilização do demonstrativo dependem de contrato e homologação com o Itaú. [Manual SISPAG, A da liquidação e nota 15](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=18)
