# Informações W no Itaú

`ItauInformativeWPayment` acrescenta registros W informativos a uma guia tributária N1–N9 ou arrecadação O na inclusão. O wrapper é opcional e reproduz o escritor ACBr Itaú: cada W contém até quatro textos ASCII imprimíveis de 40 posições, preserva maiúsculas e minúsculas, repete o sequencial lógico da guia e conta nos trailers sem alterar o valor financeiro. Também é possível envolver `ItauTaxSegmentBPayment`; os W seguem os B. Na GARE-SP, os W deste wrapper vêm após o W já solicitado em `receipt_messages`.

```python
from pagfor import ItauInformativeWPayment

# guia é uma guia tributária ou arrecadação Itaú já preenchida.
item = ItauInformativeWPayment(guia, (("Informacao 1", "Informacao 2"), ("Outra informacao",)))
# Informe item em PaymentRemittance.payments e use ItauPagForGenerator().generate(...).
```

O W informativo não é o W1 obrigatório de FGTS de outros leiautes. O SISPAG documenta o W para impressão da GARE-SP ICMS; para as demais modalidades, esta opção é compatibilidade estrutural com o ACBr e depende de confirmação e homologação bancária. Manutenção não aceita o wrapper.

Para conferir um retorno com W, use `acbr_w_compatibility=True` em `parse_itau_tax_return`, `parse_itau_concession_return` ou `parse_itau_return`. Os registros completos são expostos em `raw_w_complements`, na ordem recebida, e o lançamento não recebe baixa automática. Sem essa opção o leitor continua recusando W. A biblioteca não interpreta os textos nem garante que o banco devolva W.

[Escritor Itaú ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L973-L999) · [Manual SISPAG, W da GARE](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=42) · [Testes](../tests/test_pagfor_itau_informative_w.py)
