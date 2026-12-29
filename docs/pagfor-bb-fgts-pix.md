# Banco do Brasil: FGTS Digital por Pix QR Code

Para uma guia de FGTS Digital, use `BoletoPayment` com `barcode=""`, `pix_key` contendo a URL dinâmica extraída do campo Payload Location da guia, sem `https://`, e `pix_txid=None`. A URL tem até 79 posições. Informe no pagador o CPF ou CNPJ da empresa convenente e, no beneficiário, o CNPJ `00360305000104` da Caixa. Informe também nome das partes, vencimento, valor nominal, desconto, acréscimo, data e valor do pagamento. O valor do pagamento deve ser o valor nominal menos o desconto mais o acréscimo. A biblioteca valida a estrutura da URL, mas não confirma que ela pertence à guia ou que o valor informado corresponde a ela.

```python
from dataclasses import replace
from pagfor import IdentifiedParty, PagForGenerator

# guia é um BoletoPayment já preenchido com datas, valores e referência.
# remessa é uma PaymentRemittance do Banco do Brasil.
guia = replace(
    guia,
    barcode="",
    pix_key="pix.example.com/fgts/guia-123",
    pix_txid=None,
    payer=IdentifiedParty(remessa.company.name, remessa.company.tax_id),
    beneficiary=IdentifiedParty("Caixa Economica Federal", "00360305000104"),
)
resultado = PagForGenerator().generate(replace(remessa, payments=(guia,)))
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

O arquivo contém lote `C/98/47`, J com código de barras zerado e J52 com URL e TXID em branco. Cada lote deve ser exclusivo dessa forma. `cancel_scheduled=True` produz exclusão estrutural J `999` e J52 `99`, usando os dados informados; preserve os dados originais e homologue o cancelamento. O retorno pode ser lido por `parse_bb_boleto_return` ou `parse_bb_return`: `j52.pix_location` e `j52.pix_txid` preservam esses campos, e a baixa automática fica desativada.

A [instrução BB de 27/02/2024 para FGTS Digital](https://pt.scribd.com/document/960816985/BB-Cnab240-Para-FGTS-Digital) limita expressamente a forma 47 descrita a esse pagamento, sem estendê-la a outros QR Codes. A fonte é uma cópia da instrução e não substitui a confirmação da versão atual junto ao banco. A aceitação da remessa, da exclusão e do retorno depende de homologação do convênio.

Para CNPJ alfanumérico no FGTS Digital e nos demais boletos com Pix, consulte [as regras de identificação](pagfor-bb-qr-cnpj-alfanumerico.md).
