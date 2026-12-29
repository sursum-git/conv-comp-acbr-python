# Contas da folha Safra

Na folha Produto 590, informe `BankAccount.account_type` como `None` ou `"01"` tanto na conta da empresa quanto na do empregado. `payment_account_number` deve ficar `None`. Outros tipos e contas de pagamento são rejeitados, pois o perfil de folha não transporta esses dados; antes eram descartados ao gerar o arquivo.

O empregado deve ter a conta-salário habilitada no convênio. A biblioteca não identifica essa característica contratual nem confirma o aceite bancário. A geração e o retorno exigem homologação.

[Produto 590: cabeçalhos e segmento A](https://www.safra.com.br/data/files/B0/45/B8/C1/8BC12810A19612F7E42EF9C2/Layout_de_Arquivo_Folha_CNAB_240_Safra_V202207_visaocliente.pdf#page=4)
