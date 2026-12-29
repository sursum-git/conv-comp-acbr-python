# Mensagem e endereço no cabeçalho de lote Bradesco

O gerador Multipag aceita `batch_message` e `company_address` opcionais nas chamadas `generate`, `generate_payroll` e `generate_payroll_maintenance`:

```python
from pagfor import BradescoPagForGenerator, PostalAddress

endereco = PostalAddress("Rua Central", "12", "Recife", "50000000", "PE")
resultado = BradescoPagForGenerator().generate(
    remessa, batch_message="Pagamentos fornecedores", company_address=endereco,
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Em `generate_batches`, use `batch_messages` e `company_addresses` com uma entrada por lote; `None` preserva o preenchimento anterior daquele campo. A validação é atômica: erro em qualquer lote rejeita o arquivo completo. Os dados também podem ser informados em lotes selecionados para folha ou manutenção de folha.

A mensagem ocupa as posições 103–142; rua, número numérico, complemento, cidade, CEP e UF ocupam 143–222. O endereço não possui campo de bairro; `neighborhood` deve permanecer vazio. Os demais registros e os totais são preservados, e as opções omitidas mantêm os bytes anteriores.

O [manual Multipag Bradesco](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=17) apresenta esses campos nos cabeçalhos de pagamentos em conta, boletos e tributos. A disponibilidade e a aceitação devem ser homologadas com o convênio. [Testes focados](../tests/test_pagfor_bradesco_batch_header.py)
