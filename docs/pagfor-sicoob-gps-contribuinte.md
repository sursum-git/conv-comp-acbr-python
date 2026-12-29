# Identificadores de contribuinte GPS Sicoob

Na GPS N1, `GpsPayment.contributor_type` aceita `CPF`, `CNPJ`, `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE`, nos códigos N003 01, 02, 03, 04, 06, 07, 08 e 09. Para os tipos além de CPF/CNPJ, informe uma identificação numérica não zerada de até 14 dígitos; o gerador completa com zeros à esquerda. O adaptador não verifica dígitos de controle desses identificadores.

`parse_sicoob_tax_return` preserva o tipo e a identificação. Os tipos além de CPF/CNPJ ficam para conferência, sem baixa automática, inclusive quando `production=True`. Homologue a remessa e o retorno com a cooperativa. [Manual Sicoob, N003/N004](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=49) · [Testes](../tests/test_pagfor_sicoob_gps_identifiers.py)
