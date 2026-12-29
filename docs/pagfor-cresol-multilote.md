# Cresol: arquivo CNAB 240 com múltiplos lotes

`CresolPagForGenerator.generate_batches` reúne remessas individuais de uma mesma
empresa em um arquivo. Cada lote mantém sua modalidade e as opções aceitas por
`generate`, inclusive os perfis explícitos de arrecadação e tributos:

```python
result = CresolPagForGenerator().generate_batches(
    (remessa_conta, remessa_boleto, remessa_arrecadacao),
    batch_options=(
        {},
        {"dda": True},
        {"concession_profile": "acbr_compatibility",
         "concession_service": "22", "concession_form": "11"},
    ),
)
if result.errors:
    raise ValueError(result.errors)
arquivo_cnab = result.content
```

As remessas devem compartilhar empresa, sequência, data/hora de geração e
ambiente. O método valida cada lote, compara os cabeçalhos e as reservas dos
trailers, renumera os lotes e recalcula o trailer do arquivo. Há limite de
9.998 lotes e 999.999 registros físicos. Uma falha rejeita o arquivo inteiro;
referências iguais em lotes diferentes não são detectadas. Quando omitidas,
`batch_options` usa as opções padrão em todos os lotes.

A composição segue a estrutura de múltiplos lotes do
[provedor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L1173)
e reutiliza os geradores existentes. A aceitação das modalidades e de sua
combinação depende do convênio e da homologação com a Cresol; o perfil ACBr
de arrecadação ou tributos não comprova sua disponibilidade no banco.
