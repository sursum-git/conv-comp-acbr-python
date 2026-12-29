# Mensagem e endereço no cabeçalho de lote Caixa

`CaixaPagForConfig` aceita `batch_message` e `company_address` opcionais. Os dados são usados nos cabeçalhos dos lotes gerados com a configuração, inclusive em arquivos multilote e cancelamentos:

```python
from pagfor import CaixaPagForConfig, CaixaPagForGenerator, PostalAddress

config = CaixaPagForConfig(
    transmission_parameter="07", environment="T",
    batch_message="Pagamentos fornecedores",
    company_address=PostalAddress("Rua Central", "12", "Recife", "50000000", "PE"),
)
resultado = CaixaPagForGenerator(config).generate(remessa)
```

A mensagem ocupa as posições 103–142; rua, número, complemento, cidade, CEP e UF ocupam 143–222. O número aceita até cinco caracteres ASCII, preenchidos com zeros à esquerda. O modelo não aceita bairro nesse cabeçalho, pois não há campo para ele. Quando omitidos, os campos conservam os bytes neutros anteriores.

Em `generate_batches` e `generate_cancellation_batches`, use `batch_messages=(mensagem_1, mensagem_2)` e `batch_addresses=(endereco_1, endereco_2)` para informar valores por lote. Cada tupla precisa ter uma entrada por lote; `None` conserva o valor da configuração, enquanto mensagem vazia grava espaços. Uma falha em qualquer lote rejeita o arquivo inteiro.

Os campos seguem o [writer Caixa do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas#L168-L175). O manual bancário não estava acessível nesta revisão; confirme e homologue o preenchimento com o convênio Caixa antes de produção. [Testes focados](../tests/test_pagfor_caixa_batch_header.py)
