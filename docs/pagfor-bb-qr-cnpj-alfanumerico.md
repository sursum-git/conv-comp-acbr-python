# CNPJ alfanumérico em boletos com Pix BB

Na remessa de boleto com dados Pix no J52 e no FGTS Digital por QR (forma 47),
os cabeçalhos aceitam CNPJ alfanumérico da empresa e o J52 aceita a mesma
identificação no pagador e no beneficiário. Para FGTS Digital, o pagador deve
continuar identificado pelo CNPJ ou CPF da empresa e o beneficiário permanece
fixo no CNPJ numérico da Caixa. Os dados também podem ser reenviados na
exclusão estrutural existente, sujeita à homologação.

O CNPJ deve ter 12 caracteres ASCII maiúsculos ou dígitos, seguidos de dois
dígitos. É validado o formato, sem cálculo dos dígitos verificadores. O retorno
é preservado para conferência e não gera baixa automática com CNPJ
alfanumérico. A aceitação dos arquivos depende de homologação do convênio.

O escritor ACBr usa `tcStrCNPJ` nos cabeçalhos do [arquivo e do lote](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L102-L161) e no [J52 do boleto com ou sem chave Pix](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L416-L459). A forma 47 permanece limitada ao FGTS Digital; consulte [as regras dessa modalidade](pagfor-bb-fgts-pix.md).
