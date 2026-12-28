# Holerite na folha Itaú

`ItauPayrollStatement` acrescenta os segmentos D e E e, se necessário, F à `ItauPayrollPayment`. O pagamento usa o B de identificação e endereço já disponível na folha. Informe `purpose` para o lote, competência `MMAAAA`, rubricas e os totais do segmento D. As rubricas aceitam `credit`, `debit` ou `accumulated`; a biblioteca mantém a ordem e agrupa até quatro rubricas consecutivas do mesmo tipo em cada E. F aceita até três mensagens de 48 posições.

```python
from decimal import Decimal
from pagfor import ItauPayrollPayment, ItauPayrollStatement, ItauPayrollStatementItem

# pagamento e endereco são AccountPayment e PostalAddress já preenchidos.
holerite = ItauPayrollStatement(
    purpose="01", competence="122026",
    items=(ItauPayrollStatementItem("Salario", Decimal("2000.00"), "credit"),
           ItauPayrollStatementItem("Descontos", Decimal("300.00"), "debit")),
    total_credits=Decimal("2000.00"), total_debits=Decimal("300.00"),
    net_amount=Decimal("1700.00"), employee_code="123",
)
item = ItauPayrollPayment(pagamento, address=endereco, statement=holerite)
# Informe item em PaymentRemittance.payments e use ItauPagForGenerator().generate(...).
```

Os dados pessoais, vencimentos, bases, totais e rubricas são fornecidos pela integração. A biblioteca não calcula valores fiscais nem concilia os totais D ou os créditos e débitos E com o pagamento A. O manual exige conciliação, que cabe à integração antes do envio. O lote precisa ter a mesma finalidade em todos os holerites. Por decisão conservadora, não pode misturar pagamentos com e sem holerite; confirme com o banco se essa combinação é aceita. O limite do arquivo considera cada registro físico; o total financeiro soma somente A.

A finalidade `06` de informe anual de rendimentos e os movimentos E `4`–`9` não estão cobertos por esta API. O segmento C não é acrescentado à folha por este recurso. A nota 24 descreve os códigos de crédito e débito como obrigatórios, mas não esclarece se deve existir uma rubrica de débito quando não houver desconto; a biblioteca não inventa essa rubrica e exige ao menos uma rubrica financeira. Confirme esse caso, a contratação do serviço, os campos B/D/E/F e a aceitação do arquivo com o Itaú antes de produção.

[Manual SISPAG, segmentos D/E/F](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=24) · [Nota de movimento](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=64) · [Anexo D](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=93) · [Testes](../tests/test_pagfor_itau_payroll_statement.py)
