# Código de receita em GPS e DARF Banrisul

Nas remessas e exclusões de GPS e DARF, `revenue_code` aceita quatro, cinco
ou seis dígitos ASCII, preservando zeros à esquerda. O código ocupa as seis
posições N.111–116, alinhado à esquerda e completado com espaços à direita.
Os códigos de quatro dígitos continuam gerando os mesmos bytes anteriores.

O DARF Simples N3 continua com a receita fixa `6106`; essa receita também é
recusada em DARF normal quando informada com zeros iniciais. A biblioteca
valida o formato, não a existência, vigência ou aplicabilidade fiscal da
receita informada. O uso e o retorno dependem de confirmação e homologação
com o banco.

O [writer-base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L653-L720)
usa campo de seis posições em N1/N2; a cópia do [manual BanriPag](https://pt.scribd.com/document/806738088/Banrisul-Contas-a-Pagar-Brr-Layout-Febraban-Cnab-240-Versao-14-06-24)
define seis posições alinhadas à esquerda. O writer do ACBr formata a receita
numérica com pelo menos quatro dígitos. A implementação não habilita letras
nesse campo.

Para identificação do contribuinte por CPF na GPS, consulte [as regras de preenchimento](pagfor-banrisul-gps-cpf.md).
