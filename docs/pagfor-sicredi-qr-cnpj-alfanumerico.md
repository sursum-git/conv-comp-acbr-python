# CNPJ alfanumérico no QR Pix Sicredi

Os campos de inscrição do pagador e do beneficiário do J52 de QR Pix aceitam
CNPJ alfanumérico no formato de 12 letras maiúsculas ou dígitos seguidos por
dois dígitos. O formato é validado, sem calcular os dígitos verificadores.
O cancelamento atual preserva o J52 original e o retorno permanece para
conferência. O aceite do convênio depende de homologação com a cooperativa.

O escritor ACBr Sicredi usa `tcStrCNPJ` nos dois campos do J52; a modalidade
QR também passa por esse escritor. [Fonte Delphi, J52](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L354-L398)
