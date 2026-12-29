# Competência 13 na GPS Caixa

Para enviar uma GPS com competência do décimo terceiro salário, informe
`competence="13AAAA"` e use `tax_profile="acbr_compatibility"` em
`generate`, `generate_batches`, `generate_tax_cancellation` ou
`generate_cancellation_batches`. O perfil padrão continua recusando o mês 13.
O campo N.135–140 contém a competência exatamente como informada; o ano deve
ser diferente de zero.

O writer-base ACBr grava a competência numérica em seis posições. A
[IN RFB nº 2.110/2022](https://www.in.gov.br/en/web/dou/-/instrucao-normativa-rfb-n-2.110-de-17-de-outubro-de-2022-437619362)
prevê competência 13 para contribuições sobre o décimo terceiro, com exceção
para décimo terceiro pago em rescisão. A regra fiscal aplicável deve ser
avaliada pela integração. O [manual Caixa MO37270](https://emlume.com.br/wp-content/uploads/2024/02/TR_Anexo_I.pdf#page=29)
especifica `MMAAAA`, mas não confirma explicitamente a aceitação do mês 13 no
convênio CNAB; homologue a remessa e a exclusão com a Caixa antes do uso.

O retorno preserva `guide.period` e permanece para conferência, inclusive em
produção, sem baixa automática para competência 13.
