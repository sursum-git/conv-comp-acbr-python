# Conta de origem Cresol

Nas remessas Cresol, informe `Company.bank_account.account_type` como `None` ou `"01"` e deixe `payment_account_number=None`. Tipos diferentes e número de conta de pagamento são rejeitados: o perfil serializa agência, conta e dígitos, sem campos para esses dados adicionais.

A verificação se aplica às modalidades de pagamento e ao arquivo multilote. Ela evita descartar dados informados e não confirma que a conta ou o convênio estejam habilitados pelo banco. A homologação continua necessária.

[Escritor ACBr Cresol, cabeçalhos de arquivo e lote](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Cresol.GravarTxtRemessa.pas)
