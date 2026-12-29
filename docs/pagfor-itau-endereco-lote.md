# Endereço da empresa no lote Itaú

O parâmetro opcional `batch_address` informa o endereço da empresa no cabeçalho do lote, sem alterar os demais registros:

```python
from pagfor import ItauPagForGenerator, PostalAddress

endereco = PostalAddress("Rua das Flores", "123", "Belo Horizonte", "30101000", "MG", "Sala 9")
resultado = ItauPagForGenerator().generate(remessa, batch_address=endereco)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

Para vários lotes, use `generate_batches((remessa_a, remessa_b), batch_addresses=(endereco, None))`. Cada endereço acompanha o lote correspondente; `None` mantém o preenchimento anterior. A mesma opção funciona com conta, boleto, Pix, tributos, folha e manutenção, preservando finalidade e histórico já definidos em cada perfil.

O header registra rua em 143–172, número numérico em 173–177, complemento em 178–192, cidade em 193–212, CEP em 213–220 e UF em 221–222. Para imóvel sem número, informe `number="0"`. O header não tem campo de bairro: `neighborhood` deve ficar vazio, e seu preenchimento é rejeitado para não descartar o dado. O endereço precisa ter rua, número, cidade, CEP não zerado e UF; o complemento é opcional. Erro em qualquer lote rejeita o arquivo inteiro. Sem a opção, os bytes continuam iguais aos da versão anterior.

O leiaute segue o [escritor Itaú do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L180-L219) e o [manual SISPAG, header de lote](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=14). A aceitação do arquivo depende de homologação com o Itaú. [Testes](../tests/test_pagfor_itau_batch_address.py)
