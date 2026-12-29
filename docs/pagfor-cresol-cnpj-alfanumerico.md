# CNPJ alfanumérico na Cresol

Os cabeçalhos da empresa aceitam CNPJ alfanumérico nos perfis existentes de
conta, boleto, arrecadação e tributos. O segmento B de pagamentos em conta,
convencional ou de compatibilidade ACBr, aceita o formato na inscrição
informada. O aviso de documento do favorecido não transmitido também considera
o identificador alfanumérico. O J52 de boleto já aceitava esse formato.

Informe 12 letras maiúsculas ASCII ou dígitos seguidos por dois dígitos; a
biblioteca valida o formato, sem calcular os dígitos verificadores. Os retornos
mantêm os dados para conferência, sem baixa automática. A aceitação das
modalidades depende de homologação do convênio.

O [writer Cresol do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Cresol.GravarTxtRemessa.pas#L65-L210)
usa `tcStrCNPJ` nos cabeçalhos e no segmento B. Esta alteração não implementa
transferência Pix por chave; o leiaute do convênio para essa operação ainda é
necessário.
