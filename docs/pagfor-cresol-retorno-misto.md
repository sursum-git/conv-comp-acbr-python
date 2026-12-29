# Cresol: retorno com múltiplos lotes

`parse_cresol_return(conteudo)` lê, em um único arquivo de retorno 087, os lotes de conta, boleto, arrecadação e tributos já reconhecidos pelos leitores individuais de compatibilidade ACBr. O retorno preserva a ordem em `batches` e indica a modalidade de cada lote em `batch_types` (`account`, `boleto`, `concession` ou `tax`).

```python
from pagfor import parse_cresol_return

retorno = parse_cresol_return(conteudo_em_bytes)
for modalidade, lote in zip(retorno.batch_types, retorno.batches):
    for pagamento in lote.payments:
        print(modalidade, pagamento.payer_reference, pagamento.is_settled)
```

O leitor valida banco, tipo, versão e sequência do arquivo, numeração e estrutura dos lotes e registros, além das contagens dos trailers. `batch_total_matches` compara o total do lote com a soma dos valores previstos; `None` indica comparação indisponível. `duplicate_references` informa referências da empresa ou do banco exatamente repetidas, inclusive entre lotes e modalidades, com o número do lote e a sequência física do pagamento. Ela ignora referências vazias ou compostas apenas por zeros e não determina se lançamentos repetidos são indevidos.

Todos os pagamentos permanecem com `is_settled=False`: o leitor serve à conferência e não determina liquidação. Os perfis de arrecadação e tributos são compatibilidade estrutural, e a combinação das modalidades no retorno precisa ser confirmada pela Cresol em arquivo homologado. Cabeçalhos, trailers, ocorrências e complementos seguem disponíveis nos objetos retornados.

[Leitor Cresol do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Cresol.LerTxtRetorno.pas) · [Leitor-base CNAB 240](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas) · [Geração de remessa multilote](pagfor-cresol-multilote.md)
