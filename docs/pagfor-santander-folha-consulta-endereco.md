# Endereço em folha e consulta veicular Santander

`SantanderPagForGenerator` aceita `company_address=PostalAddress(...)` em `generate_payroll` e `generate_payroll_maintenance`. Para vários lotes de folha ou de manutenção, use `company_addresses=(endereco_1, None, ...)`, com uma entrada para cada lote. `None` mantém o preenchimento anterior do lote.

O endereço ocupa as posições 143–222 do cabeçalho: rua, número numérico, complemento, cidade, CEP e UF. O campo de bairro não existe no lote e deve ficar vazio. Nas folhas, as posições 103–142 são reservadas e permanecem em branco; não há opção de mensagem. O [manual de folha Santander](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf#page=4) descreve esses campos como opcionais.

Para consultas veiculares, `generate_vehicle_tax_query` aceita `batch_message` e `company_address`. A mensagem ocupa 103–142, seguida do mesmo endereço; o [manual de pagamentos Santander](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=26) descreve esses campos no cabeçalho tributário. As opções não alteram os detalhes nem convertem a consulta em pagamento.

Os campos omitidos mantêm os bytes anteriores. Um endereço inválido ou uma tupla desalinhada rejeita o arquivo inteiro. A aceitação do preenchimento depende de homologação com o convênio. [Testes](../tests/test_pagfor_santander_special_batch_address.py)
