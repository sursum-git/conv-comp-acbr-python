# DARF Caixa com outros identificadores de contribuinte

Para uma DARF normal N2 cujo contribuinte seja identificado por NIT/PIS/PASEP, CEI, NB, título, DEBCAD ou referência, use `CaixaDarfContributorPayment` com o `DarfPayment` original, o tipo e o identificador. Deixe `DarfPayment.taxpayer_tax_id` vazio: a API rejeita qualquer valor nesse campo para evitar descartar um documento informado.

```python
from dataclasses import replace
from pagfor import CaixaDarfContributorPayment

darf_com_cei = CaixaDarfContributorPayment(
    replace(darf, taxpayer_tax_id=""),
    contributor_type="CEI",
    contributor_id="123456789012",
)
# Inclua darf_com_cei em PaymentRemittance.payments e use o gerador Caixa.
```

Os tipos são `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE`, codificados respectivamente como 03, 04, 06, 07, 08 e 09. O identificador é numérico, não zerado e tem até 14 dígitos; é completado com zeros à esquerda. A classe não valida dígitos verificadores desses tipos.

A guia pode ser combinada, no mesmo lote, com outras DARFs normais; também é aceita em `generate_batches`, em `CaixaLinkedFundsPayment` e em `CaixaTaxPrintPayment`, inclusive combinados. A exclusão usa `generate_tax_cancellation` com o wrapper original, convênio e NSA, e segue as restrições já existentes para cancelamento; para vários lotes, use `generate_cancellation_batches` com operação `tax`. Outros bancos não aceitam este wrapper Caixa; para CPF ou CNPJ continue usando `DarfPayment` diretamente.

O retorno `parse_caixa_tax_return` preserva tipo e identificação na guia e mantém `is_settled=False` para estes seis tipos, mesmo em produção. O aceite e o retorno real dependem de homologação do convênio. [Manual Caixa MO37270 v036, campos N2.13.2 e N2.13.3](https://pt.scribd.com/document/828062412/manual-pagfor) · [Testes](../tests/test_pagfor_caixa_darf_contributor.py)
