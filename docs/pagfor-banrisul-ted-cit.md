# Identificação de transação em TED Banrisul

Para informar o CIT em uma TED, envolva o pagamento em `BanrisulTedCitPayment`. O identificador deve ser ASCII imprimível, não vazio e ter até 25 posições. Ele ocupa A.178–202; A.203–217 permanece em branco. A biblioteca transmite o campo como informado, sem calcular nem validar o significado do código.

```python
from pagfor import BanrisulTedCitPayment

# ted é um AccountPayment com transfer_method="TED" e dados já preenchidos.
item = BanrisulTedCitPayment(ted, "CIT-123")
# Inclua item em PaymentRemittance.payments e chame BanrisulPagForGenerator().generate(...).
```

O wrapper pode envolver os complementos B e C já aceitos pela TED e é compatível com a conta de pagamento, o cancelamento de transferência e o multilote. Cada segmento mantém sua sequência e o total financeiro não muda. Informe o CIT original também no cancelamento; a biblioteca não consulta o arquivo anterior. O wrapper é exclusivo de TED e rejeita Pix, OP e crédito interno.

No retorno em conta, `raw_information` preserva literalmente as 40 posições recebidas. Não há garantia de que o banco devolva o CIT enviado, e a TED permanece para conferência sem baixa automática. O manual identifica a área do CIT mas não define neste trecho sua composição; confirme os valores e homologue a remessa e o retorno com o convênio antes de produção.

[Manual Banrisul BRR, segmento A e nota G031](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=33) · [Writer Banrisul ACBr, Informação 2](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L215-L265) · [Testes](../tests/test_pagfor_banrisul_ted_cit.py)
