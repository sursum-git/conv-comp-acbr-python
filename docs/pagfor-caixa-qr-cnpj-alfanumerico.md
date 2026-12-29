# CNPJ alfanumérico no QR Pix Caixa

Na forma 47, os cabeçalhos aceitam CNPJ alfanumérico da empresa e o J52 aceita
o formato nas inscrições do pagador e do beneficiário. O pagador continua
obrigatoriamente com o mesmo CNPJ de 14 posições e nome da empresa. O CNPJ
tem 12 letras maiúsculas ASCII ou dígitos seguidos de dois dígitos; o formato é
validado, mas os dígitos verificadores não são calculados.

A exclusão estrutural deve usar os mesmos dados da inclusão e precisa de
homologação. O retorno preserva as inscrições e permanece para conferência,
sem baixa automática.

O [writer ACBr Caixa](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas#L363-L399)
usa `tcStrCNPJ` nos dois campos do J52 convencional, mas não implementa o
ramo de QR nesse complemento. A extensão do formato ao QR é uma interpretação
das mesmas posições; confirme a aceitação com a Caixa e homologue o convênio.
