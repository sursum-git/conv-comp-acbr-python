# Identificação de contribuinte na GPS Caixa

`GpsPayment.contributor_type` aceita `CPF`, `CNPJ`, `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE` para GPS sem código de barras. Os seis últimos tipos são gravados conforme os códigos 03, 04, 06, 07, 08 e 09 do campo N1.13.2; o identificador deve ser numérico, não nulo e ter até 14 dígitos, sendo completado com zeros à esquerda. O adaptador não verifica o dígito verificador desses identificadores; CPF e CNPJ continuam sujeitos às validações existentes.

`parse_caixa_tax_return` preserva o tipo e a identificação no retorno; esses seis tipos ficam para conferência (`is_settled=False`), inclusive em produção. O leiaute e a aceitação do convênio devem ser homologados junto à Caixa. [Manual MO37270 v036, campo N1.13.2](https://pt.scribd.com/document/828062412/manual-pagfor) · [Testes](../tests/test_pagfor_caixa_gps_identifiers.py)
