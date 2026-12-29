# Retorno em conta HSBC legado: leitura estrutural ACBr

`parse_hsbc_account_return(conteudo, layout="acbr_compatibility")` lê um retorno de pagamentos em conta `269/020/C/20/<01|03>/020`. O resultado contém `acbr`, com as classes compartilhadas de retorno A/B/C/D/5/Z do ACBr, e `raw_records`, com cada registro original de 240 bytes para conferência. Todos os pagamentos têm `is_settled=False`.

```python
from pagfor import parse_hsbc_account_return

retorno = parse_hsbc_account_return(conteudo_em_bytes, layout="acbr_compatibility")
for lote in retorno.acbr.batches:
    for pagamento in lote.payments:
        print(pagamento.payer_reference, pagamento.is_settled)
```

O leitor valida banco, perfil de arquivo/lote, sequenciais e contagens físicas. Ctrl-Z é aceito somente no final. Referências, dados e ocorrências lidos são estruturais e não comprovam liquidação ou conferência com a remessa.

O [leitor HSBC do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.HSBC.LerTxtRetorno.pas) herda o leitor CNAB-240 genérico, enquanto o [writer HSBC](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.HSBC.GravarTxtRemessa.pas) usa posições diferentes em partes do segmento A. Por isso, campos como valores ou referências bancárias podem aparecer vazios ou ser interpretados de maneira diferente; use `raw_records` e confirme o leiaute de retorno antes de qualquer conciliação. O perfil `020` segue o envelope da remessa convertida, não comprova o formato de um retorno real. A versão `030` e a aceitação bancária não foram verificadas. Os testes usam dados sintéticos e uma remessa alterada para exercício estrutural, não arquivo de retorno homologado.
