# Sicoob: leitura estrutural de títulos capturados

`parse_sicoob_dda_return(conteudo)` lê segmentos G e H usando as posições e datas `DDMMAAAA` do leitor CNAB 240 herdado pelo ACBr Sicoob. Cada título expõe o cedente, código de barras, datas, valores, descontos e complemento H opcional. Os registros G/H e eventuais Y são preservados em `raw_segments`; Y não é interpretado. O retorno conserva as versões do arquivo e do lote e seus cabeçalhos e trailers brutos.

```python
from pathlib import Path
from pagfor import parse_sicoob_dda_return

retorno = parse_sicoob_dda_return(Path("captura.ret").read_bytes())
for lote in retorno.batches:
    for titulo in lote.titles:
        print(titulo.creditor.name, titulo.barcode, titulo.nominal_amount)
```

O leitor exige banco `756`, arquivo de retorno, lote de informação `I/03`, sequências físicas e contagens consistentes; não fixa números de versão nem confere automaticamente os totais monetários. Ele apenas apresenta dados para conferência: não agenda pagamentos nem informa baixa. Valores e datas não interpretáveis permanecem disponíveis no campo bruto correspondente.

O [leitor Sicoob do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.LerTxtRetorno.pas) herda G/H do [leitor CNAB 240 base](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas). O formato DDA realmente disponibilizado pelo Sicoob, incluindo versões e o envelope, não foi confirmado. A compatibilidade deste leitor com um arquivo real requer amostra e homologação do convênio.
