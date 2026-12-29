# Pix Sicredi por chave sem CPF/CNPJ informado

No perfil atual `account_layout="current_089_045"`, é possível informar `IdentifiedParty(nome, "")` em `PixTransferPayment` para chaves de telefone, e-mail ou aleatória. O segmento B usa `0` na posição 18 e zeros nas posições 19–32. A chave continua obrigatória e é enviada nas posições 128–226.

Para chaves Pix em geral, `IdentifiedParty` gera destino zerado no A. Quando `Beneficiary` inclui a conta do favorecido, banco, agência e conta são validados e enviados no A, inclusive sem CPF/CNPJ nas chaves 01/02/04. Omita `account_type` e `payment_account_number`, que não têm campo próprio para essa modalidade. Esta opção altera os bytes em relação às versões anteriores, que zeravam esses dados. O retorno de chave Pix com destino preenchido fica para conferência.

Para chave CPF/CNPJ ou transferência por dados bancários, o documento continua obrigatório. O perfil legado `082/042` não foi ampliado. A exclusão no perfil atual preserva o B original.

No retorno, `parse_sicredi_account_return` identifica essas chaves e preserva a inscrição zerada, mas mantém `is_settled=False`, inclusive em produção, para conferência. A aceitação e o retorno real dependem de homologação com a cooperativa.

[Manual Sicredi, segmento B e regras de chave, páginas 12–13](https://www.sicredi.com.br/media/produtos/filer_public/2024/04/18/manual-pagamentos1804.pdf#page=12) · [Guia atual, seção 5.5](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Testes](../tests/test_pagfor_sicredi_pix_sem_documento.py)
