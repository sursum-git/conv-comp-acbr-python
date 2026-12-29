# Folha Inter em CNAB 240

`InterPagForGenerator().generate_payroll(remessa, company_address=...)` gera um lote `077/107/C/30/01/046`. Cada item é `InterPayrollPayment(payment, credit_date, address)`, envolvendo um `AccountPayment` com CPF do empregado e conta corrente Inter `077`, agência `00001-9`. `payment.payment_date` informa a data de débito e `credit_date` a data de crédito. O endereço é opcional na API; confirme com o banco se pode ser omitido.

O código de convênio da empresa, quando informado, ocupa apenas o header do arquivo e aceita letras, números e espaços, sem espaço inicial; o header do lote continua em branco. A biblioteca aceita deixá-lo vazio; confirme com o banco se isso atende ao convênio. A combinação com outras modalidades requer cabeçalho compatível e atualmente exige convênio vazio.

O segmento A informa as duas datas e a finalidade `00004`. O B informa CPF, endereço e ISPB `00416968`. A ficha do manual descreve as posições A.163–219 como brancas, apesar de classificá-las como numéricas; o arquivo segue o conteúdo indicado e precisa de homologação. As datas não podem cair em sábado ou domingo; a integração deve verificar feriados e demais regras de calendário.

`generate_batches(..., layout="current_107")` aceita `InterPayrollPayment` em lote separado de conta, boleto, arrecadação ou Pix. A aceitação da combinação depende do convênio. `parse_inter_payroll_return` e `parse_inter_return` leem o retorno A isolado sem baixa automática. A ficha pública detalha forma `01` e banco `077`; TED de folha ainda depende de leiaute específico, embora seja mencionado no diagrama geral.

Exemplo fictício: `python examples/generate_pagfor_inter_payroll.py folha_inter.rem`. Esta implementação foi baseada na [cópia do manual Inter de folha v2.1](https://pt.scribd.com/document/787891565/Manual-Folha-CNAB240-CDPJ). Confirme o convênio, os campos em branco e homologue remessa e retorno antes de produção.
