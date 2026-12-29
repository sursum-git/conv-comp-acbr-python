# Identificação CPF em GPS Banrisul

Para uma GPS com `contributor_type="CPF"`, o identificador é gravado no campo
de 14 posições N.119–132, completado com zeros à esquerda. Os três primeiros
caracteres precisam ser zeros, pois o CPF possui 11 dígitos. É possível informar
o CPF com 11 dígitos ou já preenchido no campo de 14 posições.

Identificadores com mais de 11 dígitos significativos são recusados tanto na
inclusão como na exclusão: anteriormente, a remessa podia declarar o tipo CPF
e enviar um número incompatível. Esta verificação não calcula os dígitos
verificadores. O convênio e o retorno continuam sujeitos à homologação.

O [manual BanriPag](https://pt.scribd.com/document/806738088/Banrisul-Contas-a-Pagar-Brr-Layout-Febraban-Cnab-240-Versao-14-06-24)
identifica o tipo no campo N.117–118 e o número no campo N.119–132; o
[writer-base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L653-L681)
serializa ambos, mas não valida a correspondência entre tipo e tamanho.
