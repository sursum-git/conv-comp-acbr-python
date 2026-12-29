# HSBC legado: arquivo com múltiplos lotes

`HsbcPagForGenerator.generate_batches` reúne remessas do mesmo contexto em um arquivo `269/020`. Cada lote recebe as opções de `generate`: use `tax_profile="acbr_compatibility"` para tributos ou `darj_profile="acbr_compatibility"` para DARJ.

```python
resultado = HsbcPagForGenerator().generate_batches(
    (remessa_conta, remessa_boleto, remessa_darj),
    batch_options=({}, {}, {"darj_profile": "acbr_compatibility"}),
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Os lotes devem ter a mesma empresa, sequência, data/hora de geração e ambiente, e os cabeçalhos e reservas do trailer devem coincidir. O método valida cada remessa, renumera os lotes e recalcula o trailer do arquivo. Uma falha impede a emissão parcial. O limite é de 9.998 lotes e 999.999 registros físicos. Referências repetidas entre lotes não são detectadas; a API não gera instruções de cancelamento.

A estrutura de múltiplos lotes segue o [provedor CNAB 240 do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) e reutiliza os geradores HSBC legados já disponíveis. A existência ou aceitação atual do serviço, a combinação das modalidades e o leiaute do convênio precisam ser confirmados antes do uso. [Testes focados](../tests/test_pagfor_hsbc_multilot.py)
