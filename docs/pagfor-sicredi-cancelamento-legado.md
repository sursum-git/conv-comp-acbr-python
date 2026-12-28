# Exclusão Sicredi legada 082/042

`SicrediPagForGenerator.generate_legacy_cancellation` recebe os bytes de uma remessa de inclusão legada de um lote e seleciona os pagamentos por `payer_references`, exatamente como aparecem no arquivo original. Para boletos, o gerador normaliza a referência em maiúsculas. Informe o último NSA enviado ao convênio e a data/hora de geração da nova remessa; o método usa o NSA seguinte.

```python
from datetime import datetime
from pagfor import SicrediPagForGenerator

resultado = SicrediPagForGenerator().generate_legacy_cancellation(
    conteudo_original,
    payer_references=("REF-001",),
    last_file_sequence=78,
    generated_at=datetime(2027, 1, 5, 10, 30),
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

A operação reconhece conta e Pix A/B/C, boletos e QR J/J52/J53, arrecadação O/W e tributos legados N/B/W, de acordo com a forma do lote. Ela preserva cada grupo selecionado, renumera os registros físicos e grava `999` somente no A, J, O ou N principal; no J52 Sicredi o movimento continua `01`. O cabeçalho mantém os dados da empresa e recebe nova data/hora e NSA. Os trailers contam os detalhes selecionados e somam seus valores originais. As referências selecionadas precisam existir uma única vez. A rotina confere a igualdade da identidade entre cabeçalhos, estrutura, sequência e totais, mas não valida integralmente o convênio ou a conta da origem.

Este é um perfil estrutural derivado dos writers ACBr, não um aceite da cooperativa. A chave efetiva para localizar uma inclusão legada, a preservação de B/C/J52/J53/W e o total financeiro da exclusão ainda precisam de confirmação e homologação com o Sicredi. A biblioteca não consulta se o banco recebeu ou liquidou a inclusão. O cancelador de perfil atual `089` continua disponível separadamente como `generate_cancellation`.

[Writer Sicredi ACBr: A e J52](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L221-L403) · [Writer base: J, N e O](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes](../tests/test_pagfor_sicredi_legacy_cancellation.py)
