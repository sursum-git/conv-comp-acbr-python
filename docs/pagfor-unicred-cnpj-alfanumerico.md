# CNPJ alfanumérico na Unicred 103/042

Os cabeçalhos e o segmento B de pagamentos em conta aceitam CNPJ alfanumérico no perfil Unicred 103/042. O B do Pix no perfil explícito `pix_profile="acbr_compatibility"` também aceita esse formato para o favorecido; a chave Pix continua com validação própria. Os cabeçalhos dos perfis ACBr de boleto, arrecadação e tributos usam a mesma regra. O contrato Unimed Lavras 046 mantém sua validação numérica anterior.

Informe 12 caracteres ASCII maiúsculos ou dígitos seguidos de dois dígitos. O formato é validado, sem cálculo dos dígitos verificadores. O retorno permanece para conferência, sem baixa automática. A aceitação depende de homologação com a cooperativa.

O [writer Unicred ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L75-L145) usa `tcStrCNPJ` nos cabeçalhos e no [segmento B](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L266-L297), com ou sem chave Pix. A indicação de chave por CPF/CNPJ continua sujeita às regras próprias do perfil.
