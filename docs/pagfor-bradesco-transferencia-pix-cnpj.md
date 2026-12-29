# CNPJ alfanumérico em transferência Pix Bradesco

Na transferência Pix por telefone, e-mail, chave aleatória ou dados bancários,
o CNPJ da empresa e do favorecido pode conter letras maiúsculas ASCII nas
primeiras 12 posições e dois dígitos finais. A inscrição do favorecido é
gravada no segmento B e na informação do segmento A; a da empresa aparece nos
cabeçalhos. As mesmas regras valem em arquivo com múltiplos lotes Pix.

A biblioteca valida o formato, sem conferir dígitos verificadores. A chave Pix
tem validação própria: esta alteração não habilita CNPJ alfanumérico como
chave de endereçamento. O retorno mantém a inscrição para conferência sem baixa
automática. A manutenção da transferência Pix continua fora do escopo deste
gerador. A aceitação dos identificadores requer homologação com o banco.

O [writer Bradesco do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L67-L225) usa `tcStrCNPJ` nos cabeçalhos e no segmento B, inclusive Pix.
