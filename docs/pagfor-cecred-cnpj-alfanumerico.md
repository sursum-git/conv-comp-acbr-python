# CNPJ alfanumérico na CECRED/Ailos 088

Nos arquivos de versão `088`, os cabeçalhos da empresa aceitam CNPJ
alfanumérico nas rotas existentes de conta, boleto, arrecadação e tributos.
O segmento B convencional de pagamentos em conta também aceita esse formato
para o favorecido. A inclusão e a exclusão de boletos usam o mesmo cabeçalho;
o multilote mantém as validações de compatibilidade entre arquivos.

Informe 12 caracteres ASCII maiúsculos ou dígitos seguidos de dois dígitos.
A biblioteca valida o formato, mas não calcula os dígitos verificadores.
Os leitores de retorno 088 preservam os identificadores para conferência e não
fazem baixa automática. A aceitação depende de homologação com a cooperativa.

O [writer CECRED do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancoCECRED.GravarTxtRemessa.pas#L65-L151)
usa `tcStrCNPJ` nos cabeçalhos; o [segmento B herdado](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L400-L420)
usa o mesmo formatador para a inscrição. O perfil Pix `046/103` é separado e
não foi ampliado: sua aceitação precisa de leiaute específico confirmado.
