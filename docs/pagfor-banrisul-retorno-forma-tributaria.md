# Identificação das guias federais no retorno Banrisul

Os leitores `parse_banrisul_tax_return` e `parse_banrisul_return` verificam se
o código do tributo em N.133–134 corresponde à forma do lote para GPS (`17`),
DARF (`16`) e DARF Simples (`18`). Uma divergência resulta em `ValueError`,
para evitar interpretar os campos de uma guia como se fossem de outro tipo.
O retorno dessas guias continua disponível somente para conferência.

DARJ (`21`) não usa essa verificação: suas posições 133–134 fazem parte da
inscrição estadual no complemento N8. O leitor usa a forma do lote para
selecionar essa guia, como já fazia. A aceitação dos leiautes e os dados reais
de retorno dependem de homologação bancária.

O leitor-base ACBr identifica N1, N2 e N3 pelo código do complemento antes
de interpretar os campos. [Leitor Delphi](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L1048-L1182)

O código de receita pode ocupar seis posições; consulte [a leitura da receita tributária](pagfor-banrisul-retorno-receita-tributaria.md).
