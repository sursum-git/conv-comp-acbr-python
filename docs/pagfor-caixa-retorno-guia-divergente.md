# Retorno Caixa de GPS ou DARF com tipo divergente

Os leitores tributário e misto mantêm o retorno para conferência quando o
código de tributo do registro N.133–134 não corresponde à forma de lançamento
do lote de GPS ou DARF. Nessa situação, `guide` é `None`, o campo `raw_guide`
preserva N.111–230 e `is_settled` permanece `False`.

A divergência impede escolher com segurança o leiaute do complemento. Antes,
os bytes eram interpretados usando a forma do lote, podendo apresentar
valores de outra guia. A regra para DARF Simples, DARJ e demais modalidades não
foi alterada. Cabe à integração conferir os dados com a Caixa; esta leitura
não comprova homologação do convênio.

O [writer-base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L653-L720)
grava os códigos `17` para GPS e `16` para DARF em N.133–134. O
[leitor-base](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L1048-L1144)
confere o código antes de interpretar cada complemento.
