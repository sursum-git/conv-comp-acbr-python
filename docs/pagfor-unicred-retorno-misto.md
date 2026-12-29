# Unicred Cooperativa: retorno com múltiplos lotes

`parse_unicred_return(conteudo)` lê lotes financeiros de conta/Pix, boleto, arrecadação e tributos em um retorno `136/103`, combinando os leitores individuais existentes. A ordem física é preservada em `batches` e as modalidades aparecem em `batch_types` (`account`, `boleto`, `concession` e `tax`). No lote de conta, os complementos e os dados Pix continuam disponíveis no formato do leitor Unicred específico.

```python
from pagfor import parse_unicred_return

retorno = parse_unicred_return(conteudo_em_bytes)
for modalidade, lote in zip(retorno.batch_types, retorno.batches):
    for pagamento in lote.payments:
        print(modalidade, pagamento.payer_reference, pagamento.is_settled)
```

`batch_total_matches` compara a soma dos valores previstos com o trailer do lote; `None` indica que a comparação não está disponível. `duplicate_references` sinaliza referências da empresa ou do banco repetidas após remover espaços nas extremidades, com lote e sequência física; não determina se há pagamentos duplicados.

Todos os pagamentos permanecem com `is_settled=False`. O leitor valida banco, versão, tipo e sequência de arquivo, formas, sequenciais e quantidades; aceita Ctrl-Z terminal. A composição usa os perfis e leitores ACBr existentes e precisa ser confirmada com retorno homologado da cooperativa. Não compara o retorno com a remessa ou outros arquivos.

[Leitor Unicred do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.LerTxtRetorno.pas#L65-L203) · [Leitor-base CNAB 240](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas) · [Testes](../tests/test_pagfor_unicred_return.py)
