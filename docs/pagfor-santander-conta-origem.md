# Conta de origem Santander

Na conta da empresa, informe `BankAccount.account_type` como `None` ou `"01"` e deixe `payment_account_number=None`. Os cabeçalhos dos perfis de fornecedores e folha identificam agência e conta corrente da empresa, mas não possuem campos separados para outros tipos ou números de conta de pagamento. Dados que seriam descartados agora são rejeitados.

Esta regra se aplica também aos arquivos multilote; os tipos e contas de pagamento suportados para o favorecido continuam nas respectivas modalidades. A validação não comprova habilitação da conta ou aceite do convênio.

[Manual de fornecedores, header de arquivo e lote](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=8) · [Manual de folha, headers](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf#page=3)
