# CNPJ alfanumérico em transferências Banrisul

Em crédito em conta, TED e Pix por chave não documental ou dados bancários,
o CNPJ da empresa e do favorecido pode conter letras maiúsculas ASCII nas
primeiras 12 posições e dois dígitos finais. Os cabeçalhos e o segmento B
preservam as inscrições; a biblioteca valida o formato, mas não os dígitos
verificadores. O cancelamento e a alteração de data de crédito mantêm essas
informações nas modalidades em que já eram aceitos.

A chave Pix continua com a validação própria: esta alteração não habilita CNPJ
alfanumérico como chave de endereçamento. O gerador de folha usa os mesmos
campos de empresa e favorecido em inclusão e exclusão, por compatibilidade
estrutural com o ACBr; o uso de CNPJ para favorecido de folha precisa de
confirmação do convênio. A [ordem de pagamento](pagfor-banrisul-op-cnpj-alfanumerico.md)
também aceita esse formato. No retorno, identificações alfanuméricas ficam para conferência, sem
baixa automática. A aceitação da inclusão, manutenção e retorno depende de
homologação com o banco.

O [writer Banrisul do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L67-L335)
usa `tcStrCNPJ` nos cabeçalhos e no segmento B convencional e Pix.
