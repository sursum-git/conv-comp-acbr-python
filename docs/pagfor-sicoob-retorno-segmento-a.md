# Segmento A no retorno Sicoob

Os leitores `parse_sicoob_account_return` e `parse_sicoob_return` preservam o
registro A completo de cada pagamento em `payment.raw_segment_a`. A posição
230 fica disponível separadamente em `payment.beneficiary_notice`, como aviso
ao favorecido. Os campos também estão disponíveis para folha e Pix; a leitura
não altera os critérios de `is_settled`.

O guia Sicoob atual reserva as posições 218–219. Elas ficam no registro bruto,
sem interpretação como finalidade DOC, apesar da leitura genérica do ACBr.
O resultado representa o que estava no arquivo, sem validar o significado do
aviso ou confirmar liquidação. A homologação com o retorno do convênio segue
necessária.

[Guia Sicoob, segmento A da folha](https://www.sicoob.com.br/documents/20128/1635942/Folha_Pagamento_CNAB_240.pdf/a4fd337e-6004-1cc3-f848-03f1727e82f2?download=true&t=1747666718558&version=1.0#page=12) · [Guia Sicoob, pagamentos](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240.pdf/1c857be9-c3a0-64bd-a023-604533f9bf68?download=true&t=1745426919012&version=1.0#page=38) · [Leitor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L527-L575)
