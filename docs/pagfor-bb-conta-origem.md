# Conta de origem Banco do Brasil

Na conta da empresa, informe `BankAccount.account_type` como `None` ou `"01"` e deixe `payment_account_number=None`. Os cabeçalhos identificam agência, conta corrente e dígitos da empresa, sem campos separados para outros tipos ou número de conta de pagamento. Dados que seriam descartados agora são rejeitados.

A regra também se aplica à folha, às exclusões e aos arquivos multilote. Ela não altera as modalidades aceitas para os favorecidos nem confirma a habilitação da conta no convênio.

[Manual BB de pagamentos, headers de arquivo e lote](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=4)
