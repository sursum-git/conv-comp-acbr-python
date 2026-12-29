# Segmento C no retorno de transferências Inter

`parse_inter_account_return` e `parse_inter_return` aceitam um segmento C opcional após A e B em lotes de crédito em conta, TED ou Pix. O conteúdo integral fica em `payment.raw_c_complement`, sem interpretação de campos ou ocorrências. Sem C, o atributo é `None` e o comportamento anterior é mantido. A sequência física deve ser A → B → C; B continua obrigatório e C repetido ou fora de ordem é rejeitado.

Pagamentos com C permanecem para conferência, inclusive em produção e com ocorrência `00`, pois o manual consultado não detalha o conteúdo de C. A aceitação e a estrutura do segmento precisam ser confirmadas com um retorno real homologado. [Manual Inter v1.20, composição do lote](https://pt.scribd.com/document/900333115/Manual-CNAB240-Pagamentos) · [Testes](../tests/test_pagfor_inter_account_return.py)
