# CNPJ alfanumérico no QR Pix Bradesco

Para `BoletoPayment` com QR Pix, o gerador Bradesco aceita CNPJ alfanumérico no cadastro da empresa e nas inscrições de pagador e beneficiário do J52. A representação mantém as posições dos cabeçalhos e do J52; CPF e CNPJ numérico continuam aceitos. O formato exige 12 caracteres ASCII alfanuméricos maiúsculos seguidos de dois dígitos. A biblioteca verifica o formato, mas não os dígitos verificadores.

Essa ampliação segue o escritor ACBr para o cabeçalho e J52. A chave Pix é validada separadamente, sem assumir que o banco aceite CNPJ alfanumérico como chave. O retorno Pix permanece para conferência, e a aceitação dos documentos alfanuméricos depende de homologação do convênio. [Escritor Bradesco ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L239-L282) · [Manual Multipag J52 Pix](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=27) · [Testes](../tests/test_pagfor_bradesco_pix_boleto_cnpj.py)

Para transferência Pix, veja [as regras do CNPJ alfanumérico nos segmentos A e B](pagfor-bradesco-transferencia-pix-cnpj.md).
