# Mensagem e endereço no lote Sicoob

`SicoobPagForGenerator.generate` aceita `batch_message` e `company_address` opcionais no cabeçalho de lote. O endereço usa `PostalAddress` com rua, número numérico, complemento opcional, cidade, CEP e UF:

```python
from pagfor import PostalAddress, SicoobPagForGenerator

endereco = PostalAddress("Rua das Flores", "123", "Belo Horizonte", "30101000", "MG", "Sala 9")
resultado = SicoobPagForGenerator().generate(
    remessa, batch_message="Pagamentos", company_address=endereco,
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

A mensagem ocupa 103–142 e o endereço 143–222. O bairro não tem campo no cabeçalho e, se informado, é rejeitado. Para imóvel sem número, use `number="0"`. O manual consultado descreve número numérico; o writer ACBr usa `tcStrZero`. O perfil Python segue a regra numérica do manual. Sem opções, os bytes permanecem iguais aos anteriores.

Para `generate_batches`, informe `batch_messages` e `company_addresses` como tuplas alinhadas aos lotes, usando `None` para omitir a opção. Um valor inválido rejeita todo o arquivo. No lote de folha, 103–142 contém obrigatoriamente `payroll_name`: qualquer `batch_message` para esse lote é rejeitada. Use `company_address` em `generate_payroll` ou a entrada correspondente em `company_addresses` para informar seu endereço sem alterar o nome da folha.

O leitor de folha mantém o retorno para conferência quando recebe endereço preenchido, sem baixa automática. A aceitação dos dados e a interpretação do retorno real dependem de homologação com o convênio Sicoob.

[Writer Sicoob ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas) · [Manual Sicoob, lote de transferências](https://www.sicoob.com.br/documents/2066009/200082199/Manual_de_importacao_de_arquivos_CNAB_240%2B5.pdf/f132e689-bd2a-4001-dc57-0ecbe5e0dc78?download=true&t=1716405175833&version=1.0#page=13) · [Manual de folha](https://www.sicoob.com.br/documents/2066009/200082199/Manual_de_importacao_de_arquivos_CNAB_240%2B5.pdf/f132e689-bd2a-4001-dc57-0ecbe5e0dc78?download=true&t=1716405175833&version=1.0#page=33) · [Testes](../tests/test_pagfor_sicoob_batch_header.py)
