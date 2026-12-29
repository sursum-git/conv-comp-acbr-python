# Exclusão estrutural de DARJ na Caixa

Para gerar uma solicitação de exclusão N8, envie a guia `DarjPayment` original a `CaixaPagForGenerator.generate_acbr_darj_cancellation`, informando o convênio original completo e o último NSA enviado. A remessa deve usar o NSA imediatamente posterior:

```python
resultado = gerador.generate_acbr_darj_cancellation(
    remessa_darj,
    original_agreement_code="001234010098",
    last_file_sequence=6,
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Informe `payer_reference` numérico positivo e mantenha `our_number` vazio. O N8 preserva os dados da guia e recebe movimento `900`; o valor do trailer do lote é zero. A combinação de Seu Número, data e valor não pode repetir no pedido. Para reunir exclusões em um arquivo, use `generate_cancellation_batches(..., operations=("darj_acbr", ...), original_agreement_code=..., last_file_sequence=...)`; as mesmas identidades não podem repetir entre lotes.

Esta é uma saída estrutural: o [writer N8 genérico do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L629-L650) aceita movimento e o [writer N8](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L870-L906) usa esse registro. O manual Caixa não confirma especificamente a exclusão DARJ nem a chave de identificação dessa modalidade. Confirme o convênio, a chave e o total com o banco e homologue remessa e retorno antes de produção. O retorno continua para conferência, sem baixa automática. [Testes focados](../tests/test_pagfor_caixa_darj_cancellation.py)
