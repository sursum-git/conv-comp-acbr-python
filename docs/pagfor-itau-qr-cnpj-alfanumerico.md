# CNPJ alfanumérico no QR Pix Itaú

Os campos de inscrição do pagador e do beneficiário no J52 da remessa de QR
Pix aceitam CNPJ com 12 letras maiúsculas ou dígitos seguidos por dois dígitos.
O formato é validado, mas os dígitos verificadores não são calculados. A opção
está disponível nos perfis de arquivo 080 e 081; a aceitação pelo banco precisa
de homologação. O retorno de QR Pix permanece para conferência, sem baixa
automática.

O [escritor ACBr Itaú](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L536-L577) usa `tcStrCNPJ` para pagador e beneficiário do J52, inclusive quando o complemento contém uma chave Pix.
