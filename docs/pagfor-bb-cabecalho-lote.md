# Mensagem e endereço no cabeçalho de lote BB

`PagForGenerator` aceita `batch_message` e `company_address` opcionais em
`generate`, `generate_payroll`, `generate_payroll_cancellation` e
`generate_fgts_cancellation`:

```python
from pagfor import PagForGenerator, PostalAddress

endereco = PostalAddress("Rua Central", "12", "Brasilia", "70000000", "DF")
resultado = PagForGenerator().generate(
    remessa, batch_message="Pagamentos fornecedores", company_address=endereco,
    batch_message_profile="acbr_compatibility",
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Para `generate_batches`, informe `batch_messages` e `company_addresses` como
tuplas com uma entrada por lote. `None` preserva o conteúdo padrão do campo no
lote correspondente; omitir as opções preserva os bytes anteriores. As
opções valem também para lotes de folha e exclusões selecionados no multilote.
Uma opção inválida rejeita todo o arquivo.

A mensagem ocupa as posições 103–142 e o endereço as posições 143–222,
com logradouro, número numérico, complemento, cidade, CEP e UF. Esse endereço
não contém bairro: `neighborhood` deve ficar vazio. No perfil Pix, sem
endereço informado permanece o preenchimento padrão anterior. O manual BB
consultado classifica o endereço como opcional e não tratado. Ele reserva
mensagem para uso exclusivo do banco, enquanto o writer ACBr preenche a
informação livremente. Por isso, mensagem só é aceita com
`batch_message_profile="acbr_compatibility"`, inclusive no multilote, e seu
uso depende de confirmação do convênio. A aceitação de cada modalidade exige
homologação.

[Writer BB do ACBr, geração do registro 1](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas) · [Manual BB Pix](https://pt.scribd.com/document/1011665786/Pix-Transferencia-via-CNAB240) · [Manual BB pagamentos](https://pt.scribd.com/document/596309402/Manual-de-Particularidades-do-BB-para-Pagamentos-no-CNAB240-11-2020) · [Testes](../tests/test_pagfor_bb_batch_header.py)
