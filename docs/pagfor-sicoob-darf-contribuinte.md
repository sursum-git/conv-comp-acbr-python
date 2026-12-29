# DARF Sicoob com outros identificadores de contribuinte

Use `DarfContributorPayment` para envolver uma `DarfPayment` (N2) ou `DarfSimplesPayment` (N3) e informar `contributor_type` e `contributor_id` alternativos. Deixe `taxpayer_tax_id` da guia interna vazio; a biblioteca recusa documento adicional para não ignorá-lo.

```python
from dataclasses import replace
from pagfor import DarfContributorPayment

guia_com_cei = DarfContributorPayment(
    replace(darf, taxpayer_tax_id=""),
    contributor_type="CEI",
    contributor_id="123456789012",
)
# Inclua a guia em PaymentRemittance.payments e use SicoobPagForGenerator().generate().
```

Os tipos `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE` são gravados como 03, 04, 06, 07, 08 e 09. O identificador deve ser numérico, não zerado e ter até 14 dígitos; é completado à esquerda com zeros. A biblioteca não valida seus dígitos verificadores. Cada lote deve conter somente N2 ou somente N3; pode combinar identificadores alternativos com CPF/CNPJ do mesmo tipo de guia. `generate_batches` permite separar N2 e N3 em lotes do mesmo arquivo.

O retorno `parse_sicoob_tax_return` preserva o tipo e o número e mantém esses pagamentos para conferência, sem baixa automática. O convênio precisa ser homologado. O modelo genérico também é aceito na Caixa para N2; o nome anterior `CaixaDarfContributorPayment` continua disponível com o mesmo comportamento, exclusivo para Caixa. Não há cancelamento de DARF Sicoob por arquivo nesta implementação.

[Manual Sicoob, tabela N e notas N003/N004](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240.pdf/1c857be9-c3a0-64bd-a023-604533f9bf68?download=true&t=1745426919012&version=1.0#page=56) · [Testes](../tests/test_pagfor_sicoob_darf_contributor.py)
