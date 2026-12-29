# Conta de origem Bradesco

Na conta da empresa, informe `BankAccount.account_type` como `None` ou `"01"` e deixe `payment_account_number=None`. O cabeçalho Multipag identifica agência, conta corrente e dígitos da empresa, sem campos separados para outros tipos ou conta de pagamento. Dados que seriam descartados agora são rejeitados.

A regra também se aplica à folha, aos tributos, às manutenções e aos arquivos multilote. Ela não altera as contas aceitas para favorecidos nem confirma a habilitação da conta no convênio.

[Manual Multipag Bradesco, cabeçalho de arquivo](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=10)
