# Campos adicionais no retorno Santander

Os leitores de conta, folha e misto Santander preservam o segmento A completo
em `payment.raw_segment_a`, com 240 caracteres. Para contas e Pix, o campo
`beneficiary_notice` expõe a posição 230. Para TED e Pix, `ted_purpose` expõe
as posições 220–224, chamadas de finalidade TED no manual Santander; o campo
`purpose_complement` existente preserva as posições 225–226. Em folha, os
dois novos campos estruturados ficam como `None`: consulte o registro bruto.

`information_2` continua apresentando a mensagem 178–217 para pagamentos
convencionais. Nos retornos identificados como TED judicial, a mensagem é
interpretada em `payment.judicial` e permanece disponível no segmento bruto.
Esses campos adicionais não modificam as condições para baixa. A interpretação
deve ser conferida com um retorno real homologado.

[Manual Santander v11.7, segmentos A de fornecedores e Pix](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=10)
· [Leitor ACBr Santander](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.LerTxtRetorno.pas#L103-L106)
· [Testes](../tests/test_pagfor_santander_return_fields.py)
