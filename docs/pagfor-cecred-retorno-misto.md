# CECRED/Ailos: retorno com múltiplos lotes

`parse_cecred_return(conteudo)` lê lotes financeiros de conta, boleto, arrecadação e tributos em um retorno `085/088`, combinando os leitores individuais de compatibilidade ACBr. O arquivo preserva a ordem em `batches` e informa as modalidades em `batch_types` (`account`, `boleto`, `concession` e `tax`). O serviço 20 com forma 45 do arquivo 088 é apenas leitura estrutural: o B Pix não é interpretado. O perfil Pix Ailos de arquivo 046/lote 103 usa `parse_cecred_pix_return` separadamente.

```python
from pagfor import parse_cecred_return

retorno = parse_cecred_return(conteudo_em_bytes, b_layout="acbr_information")
for modalidade, lote in zip(retorno.batch_types, retorno.batches):
    for pagamento in lote.payments:
        print(modalidade, pagamento.payer_reference, pagamento.is_settled)
```

`b_layout` aceita `conventional` (padrão) ou `acbr_information` para interpretar os complementos B de conta nas formas 01/03/41. A interpretação precisa corresponder ao formato do convênio. `batch_total_matches` compara os valores previstos com o trailer; `None` indica comparação indisponível. `duplicate_references` registra referências empresariais ou bancárias repetidas após remover espaços nas extremidades, com lote e sequência física; não conclui que sejam pagamentos duplicados.

Todos os itens permanecem com `is_settled=False`. O leitor valida envelopes, formas, sequenciais e quantidades de registros, aceita Ctrl-Z terminal e preserva cabeçalhos, trailers e complementos. A composição de modalidades e a interpretação do retorno são compatibilidade estrutural com os leitores ACBr existentes; precisam ser confirmadas com arquivo homologado da cooperativa.

[Provedor CNAB 240 do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas) · [Pix Ailos 046/103](pagfor-cecred-pix.md) · [Testes do retorno misto](../tests/test_pagfor_cecred_return.py)
