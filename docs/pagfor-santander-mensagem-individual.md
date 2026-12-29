# Mensagem individual Santander no segmento A

`SantanderPagForGenerator.generate` aceita `payment_messages` como uma tupla com uma entrada por pagamento, na mesma ordem da remessa. Use `None` para manter o registro sem alterações:

```python
resultado = SantanderPagForGenerator().generate(
    remessa, payment_messages=("Pagamento da nota 123", None),
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

O texto ocupa A.178–217 e é normalizado para maiúsculas ASCII. Em `generate_batches`, passe uma tupla por lote, por exemplo `payment_messages=(("Primeiro",), None)`. Um pagamento com mensagem precisa possuir seu próprio segmento A; boletos, arrecadação e tributos sem A não aceitam mensagem individual. Em OP com `receipt_message` preenchida e em TED judicial, esse campo já possui outra informação: uma segunda mensagem é rejeitada, sem alterar a original. A mensagem Pix do segmento B é independente e permanece preservada. As APIs separadas de folha e consulta veicular não recebem esta opção.

O retorno lido por `parse_santander_account_return` e `parse_santander_return` expõe a mensagem recebida em `payment.information_2`. Para TED judicial identificada pela estrutura do segmento A ou pelo indicador J no segmento B, a informação fica em `payment.judicial.raw_information` e `information_2` fica vazio. Uma mensagem iniciada por `JUD`, sem estrutura judicial nem indicador J, permanece em `information_2` e não é classificada como judicial, mas impede a baixa automática por ser ambígua. Uma mensagem que coincida com a estrutura judicial será tratada como judicial; a conferência humana é necessária. Sem a opção, os bytes da remessa permanecem iguais. A emissão e o conteúdo dos avisos dependem do convênio e de homologação com o banco.

[Manual Santander, segmento A e nota G016](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45) · [Writer ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas) · [Testes](../tests/test_pagfor_santander_payment_messages.py)
