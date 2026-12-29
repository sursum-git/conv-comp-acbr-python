# Mensagem e endereço no lote Santander

`SantanderPagForGenerator.generate` aceita `batch_message` e `company_address` opcionais para preencher a mensagem e o endereço da empresa no cabeçalho do lote. O endereço usa `PostalAddress`: rua, número numérico, complemento, cidade, CEP e UF. O cabeçalho não possui campo de bairro; se informado, o gerador rejeita o endereço. O texto é normalizado em maiúsculas ASCII.

Em `generate_batches`, informe `batch_messages` e `company_addresses` como tuplas com uma entrada por lote; use `None` para omitir cada opção. As opções são validadas antes da montagem final e um erro não retorna arquivo parcial. Quando omitidas, os bytes gerados permanecem iguais ao comportamento anterior. A folha e sua manutenção aceitam endereço, sem mensagem no campo reservado; a consulta veicular aceita mensagem e endereço. [Detalhes](pagfor-santander-folha-consulta-endereco.md)

O segmento ocupa as posições 103–222 conforme o [manual Santander v11.7, cabeçalho de lote](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=9) e o [writer Santander ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas). Confirme o uso e homologue a remessa com o convênio.

[Testes focados](../tests/test_pagfor_santander_batch_header.py)
