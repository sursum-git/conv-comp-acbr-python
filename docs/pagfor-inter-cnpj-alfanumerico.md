# CNPJ alfanumérico no perfil ACBr Inter 103

No perfil de compatibilidade ACBr `103/000`, os cabeçalhos da empresa e o
segmento B convencional de pagamentos em conta aceitam CNPJ alfanumérico.
O J52 de boletos com Pix também aceita o formato no pagador e no beneficiário;
o boleto convencional já o aceitava. Conta, boleto, arrecadação e tributos
podem usar o novo formato no cabeçalho. Os retornos desse perfil continuam
para conferência, sem baixa automática.

Informe 12 letras maiúsculas ASCII ou dígitos seguidos de dois dígitos. A
biblioteca valida o formato, sem calcular os dígitos verificadores. O aceite
de cada modalidade precisa de homologação com o convênio. A alteração não
amplia as validações do leiaute atual `107/046` nem da folha.

O [writer Inter do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Inter.GravarTxtRemessa.pas#L70-L296)
usa `tcStrCNPJ` nos cabeçalhos, no B e no J52, inclusive quando há chave Pix.
