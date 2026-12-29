# Itaú: agência no Pix para conta de pagamento

No Pix Itaú por dados bancários (`pix_key=None`) para conta de pagamento, use `Beneficiary` com `BankAccount.account_type="02"`, `payment_account_number` numérico de 20 dígitos e `branch_number` numérico de até cinco dígitos. O segmento A grava o número da conta nas posições 24–43, o tipo `PG` em 113–114 e a agência em 225–229.

O modelo também contém os campos de conta corrente convencional, mas não há posição para eles nesse perfil: deixe `account_number` vazio ou zerado e `branch_digit`, `account_digit` e `branch_account_digit` vazios (`""`, espaço ou `None`). Dados não representáveis são rejeitados, sem arquivo parcial. Esta regra muda o comportamento anterior, que aceitava esses dados e não os enviava. Contas corrente e poupança mantêm o formato anterior.

O retorno Pix mantém o segmento A em `raw_pix_a` e o lançamento para conferência, sem baixa automática. As posições seguem o [manual SISPAG v086, segmento A e nota 44](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=72); a aceitação do perfil `B05` e do retorno exige homologação com o Itaú. [Testes focados](../tests/test_pagfor_itau_pix_payment_account_branch.py)
