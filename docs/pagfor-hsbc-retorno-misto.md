# HSBC legado: retorno financeiro misto

`parse_hsbc_return(conteudo, layout="acbr_compatibility")` lê um arquivo
estrutural `269/020` com lotes de conta, boleto, arrecadação e tributos. O
perfil é explícito porque o leiaute de retorno real ainda precisa ser
confirmado. A leitura não determina liquidação: os pagamentos ficam para
conferência, com `is_settled=False`.

```python
from pagfor import parse_hsbc_return

retorno = parse_hsbc_return(conteudo_em_bytes, layout="acbr_compatibility")
for modalidade, lote in zip(retorno.batch_types, retorno.batches):
    for pagamento in lote.payments:
        print(modalidade, pagamento.payer_reference, pagamento.is_settled)
```

Os lotes preservam a ordem física e identificam as modalidades como `account`,
`boleto`, `concession` e `tax`. São aceitos conta `C/20/01|03`, boleto
`C/20/30|31`, arrecadação `C/20/13` e tributos `C/22` dos perfis já
suportados pelos leitores individuais, com versão de lote `020`. O leitor
verifica o envelope, os sequenciais e as contagens físicas; um Ctrl-Z é aceito
somente no final do arquivo.

O resultado expõe `file_version`, `file_sequence`, `generated_on`, `batches`,
`batch_types`, `header_occurrences`, `trailer_occurrences`, `raw_header`,
`raw_trailer` e `raw_records`. Os registros
originais em `raw_records` permitem examinar os 240 bytes de cada linha sem
depender da interpretação dos campos. A função não confronta a remessa nem
deduz duplicidade ou conciliação dos totais financeiros.

O [leitor HSBC do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.HSBC.LerTxtRetorno.pas)
herda o leitor genérico, enquanto o [writer HSBC](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.HSBC.GravarTxtRemessa.pas)
usa posições diferentes em partes do segmento A. Assim, referências e valores
podem ser interpretados de outra forma ou permanecer vazios: confira os
registros brutos e o leiaute de retorno antes de conciliar. A leitura é uma
compatibilidade estrutural com o ACBr; não comprova a disponibilidade atual do
serviço nem substitui um retorno real homologado.
