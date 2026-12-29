# CNPJ alfanumérico no Safra 103/000

No perfil de fornecedores ACBr, cabeçalhos e o segmento B convencional ou
rico aceitam CNPJ alfanumérico da empresa e do favorecido, respectivamente.
Boletos convencionais e QR Pix aceitam o mesmo formato nos J52. O perfil de
folha Produto 590 é separado e não foi ampliado.

Informe 12 caracteres ASCII maiúsculos ou dígitos seguidos por dois dígitos.
A biblioteca valida o formato, mas não calcula dígitos verificadores. Os
retornos do perfil de fornecedor permanecem para conferência, sem baixa
automática. A aceitação dos arquivos depende de homologação com o convênio.

O [writer Safra ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Safra.GravarTxtRemessa.pas#L65-L139)
usa `tcStrCNPJ` nos cabeçalhos e no [segmento B](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Safra.GravarTxtRemessa.pas#L190-L215).
O [J52 herdado](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L542-L589)
usa o mesmo formatador, inclusive para os dados Pix.
