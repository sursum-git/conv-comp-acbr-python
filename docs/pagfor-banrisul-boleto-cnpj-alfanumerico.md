# CNPJ alfanumérico no boleto Banrisul

Boletos convencionais (formas 30 e 31) e o QR puro (forma 47) aceitam CNPJ
alfanumérico da empresa nos cabeçalhos e do pagador e beneficiário no J52. No
boleto convencional, o sacador/avalista também aceita esse formato. A exclusão
estrutural existente de boleto convencional preserva o J52 original.

Informe 12 letras ASCII maiúsculas ou dígitos seguidos de dois dígitos; a
biblioteca valida o formato, sem calcular os dígitos verificadores. O retorno
permanece para conferência quando contém inscrições alfanuméricas, sem baixa
automática. A aceitação bancária depende de homologação do convênio.

O [writer Banrisul ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L75-L143)
usa `tcStrCNPJ` nos cabeçalhos e nas três inscrições do
[J52](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L380-L418).
O uso no QR depende da interpretação dos mesmos campos e deve ser confirmado
com a instituição.
