# Segmento B tributário no Banco do Brasil

`BBTaxSegmentBPayment` envolve uma guia tributária N1–N8 e uma tupla não vazia de `AcbrSupplierSegmentB`. O gerador grava cada B depois de N, com sequenciais físicos próprios. Cada B conta no trailer, mas não altera o valor financeiro da guia. Para acrescentar informações W, envolva esse objeto em `BBPaymentWithComplementaryInformation`: a ordem será N/B/W.

```python
from pagfor import AcbrSupplierSegmentB, BBTaxSegmentBPayment, PostalAddress

# guia é uma guia tributária BB já preenchida.
endereco = PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP")
complemento = AcbrSupplierSegmentB("11222333000181", endereco, document_code="GUIA-1")
item = BBTaxSegmentBPayment(guia, (complemento,))
# Inclua item em PaymentRemittance.payments e gere a remessa normalmente.
```

O documento no B é informado pela integração; a biblioteca não presume que seja idêntico ao contribuinte da guia. O campo ISPB é recusado, pois o writer BB reserva essas posições. A inclusão pode compor arquivo multilote; manutenção com B não é suportada por esta opção. O retorno tributário já preserva B em `raw_b_complements` e mantém esses pagamentos para conferência, sem baixa automática.

O formato reproduz o mesmo escritor B chamado pelo ACBr após N1–N8. O manual BB não confirma o tratamento de todos os campos de B em tributos: confirme o convênio e homologue remessa e retorno antes de produção. [Escritor B BB](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L287-L332) · [Chamadas em N](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L465-L705) · [Testes](../tests/test_pagfor_bb_tax_segment_b.py)
