# CNPJ alfanumérico em ordem de pagamento Banrisul

Em `BanrisulOrderPayment`, o CNPJ da empresa e o do favorecido podem conter
letras maiúsculas ASCII ou dígitos nas primeiras 12 posições e dois dígitos no
final. As inscrições são preservadas nos cabeçalhos e no segmento B, inclusive
nas operações de exclusão e alteração de data já disponíveis.

O formato é validado, sem calcular os dígitos verificadores. O retorno é
preservado para conferência, sem baixa automática da ordem de pagamento. A
aceitação da inclusão, da manutenção e do retorno com CNPJ alfanumérico
depende de homologação do convênio com o banco.

O [writer Banrisul do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L67-L335)
usa `tcStrCNPJ` nos cabeçalhos e no segmento B convencional.
