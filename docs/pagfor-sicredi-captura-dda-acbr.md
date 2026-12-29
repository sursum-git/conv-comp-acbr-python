# Sicredi: leitura estrutural de títulos capturados

`parse_sicredi_dda_return(conteudo_em_bytes)` lê os segmentos G e H de boletos capturados conforme o leitor Sicredi do ACBr. O arquivo precisa identificar o banco `748`, retorno `2`, lote de informação de serviço `03` e contagens e sequências CNAB coerentes. As versões e a forma de lançamento recebidas são expostas, sem presumir quais são aceitas pelo banco. G é obrigatório; H é opcional. Segmentos Y após o título são mantidos em `raw_segments`, sem interpretação.

```python
from pagfor import parse_sicredi_dda_return

with open("retorno_sicredi.ret", "rb") as arquivo:
    retorno = parse_sicredi_dda_return(arquivo.read())
for lote in retorno.batches:
    for titulo in lote.titles:
        print(titulo.barcode, titulo.creditor.name, titulo.due_date, titulo.nominal_amount)
```

As datas específicas de G/H são interpretadas como `AAAAMMDD`, conforme o `tcDatISO` usado pelo ACBr, e também permanecem nos campos `*_raw`. Datas inválidas ficam como `None`. O valor de juros é preservado tal como recebido, sem aplicar o corte presente no leitor Delphi. Os headers, trailers e registros de cada título são preservados para conferência. Não há agendamento, pagamento ou baixa automática.

O [leitor Sicredi do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.LerTxtRetorno.pas) fornece os campos G/H e o [leitor base](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/ACBrPagForLerTxt.pas) define a interpretação de `tcDatISO`. Esta é compatibilidade estrutural com a fonte: ainda não foi confirmado um arquivo DDA real ou o envelope específico usado pelo convênio Sicredi. Confirme e homologue antes de integrar ao fluxo operacional.
