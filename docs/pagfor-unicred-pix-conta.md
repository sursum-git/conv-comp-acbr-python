# Unicred: dados de conta no Pix de compatibilidade ACBr

No perfil `pix_profile="acbr_compatibility"`, a conta de `Beneficiary` ocupa os campos de banco, agência, número e dígitos do segmento A. Os campos `BankAccount.account_type` e `BankAccount.payment_account_number` não possuem representação nesse perfil e devem ficar como `None`, tanto para pagamento por chave como por dados bancários (`pix_key=None`).

Anteriormente, esses dois campos eram aceitos e descartados. Agora a geração rejeita a remessa com um diagnóstico, sem devolver conteúdo parcial. A alteração evita que uma integração suponha que esses dados foram enviados.

O perfil é uma conversão do escritor ACBr, não comprovação de aceite bancário. Confirme com a Unicred o leiaute do convênio caso precise de tipo ou número de conta de pagamento e homologue a remessa antes do uso. [Escritor ACBr Unicred](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L237-L280) · [Testes](../tests/test_pagfor_unicred_pix_account_representation.py)
