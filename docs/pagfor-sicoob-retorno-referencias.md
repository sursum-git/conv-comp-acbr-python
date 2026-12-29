# Referências em retornos mistos Sicoob

`parse_sicoob_return` verifica a referência da empresa (`payer_reference`) em todas as modalidades e lotes do mesmo arquivo. Se uma referência identificável aparecer mais de uma vez, os lançamentos correspondentes ficam com `is_settled=False` para conferência. A repetição não comprova pagamento duplicado: a integração deve analisar os pagamentos.

A comparação preserva valores e ordem, remove apenas espaços à direita e respeita maiúsculas e minúsculas. Referências vazias, com zeros apenas, não ASCII ou desalinhadas à esquerda não são consideradas identificáveis nessa verificação. A referência da empresa não é comparada com o Nosso Número ou com protocolos e autenticações: estes possuem seus controles próprios.

Essa conferência atua sobre o arquivo lido e não compara outros arquivos nem a remessa. O retorno efetivo e as regras de conciliação devem ser homologados com o banco e a integração.

[Testes dos retornos mistos](../tests/test_pagfor_sicoob_return.py) · [Guia Sicoob, registros A, J, O e N](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf)
