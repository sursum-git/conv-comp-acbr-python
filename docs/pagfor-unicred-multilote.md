# Unicred: arquivo com múltiplos lotes

`UnicredCooperativaPagForGenerator.generate_batches` reúne remessas previamente válidas de conta, boleto, Pix, arrecadação e tributos no mesmo arquivo. Cada lote aceita as opções de `generate`:

```python
from pagfor import UnicredCooperativaPagForGenerator

resultado = UnicredCooperativaPagForGenerator().generate_batches(
    (remessa_conta, remessa_pix, remessa_arrecadacao),
    batch_options=(
        {},
        {"pix_profile": "acbr_compatibility"},
        {"concession_profile": "acbr_compatibility",
         "concession_service": "22", "concession_form": "11"},
    ),
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Empresa, sequência, data/hora e ambiente devem ser iguais; o cabeçalho e a reserva do trailer também precisam coincidir. Cada lote mantém seus registros e opções. O arquivo renumera os lotes e recalcula o trailer, admitindo até 9.998 lotes e 999.999 registros físicos. Qualquer erro rejeita o arquivo completo. A API não detecta referências repetidas entre lotes nem cria instruções de cancelamento.

Em todos os perfis, a conta de origem aceita conta corrente (`account_type=None` ou `"01"`); o mesmo vale para a conta do favorecido nas transferências convencionais A/B, inclusive com segmento C. Poupança, conta de pagamento e número específico de conta de pagamento são rejeitados nesses casos, pois não são representados nos campos correspondentes. A regra vale para multilote e não modifica as regras da conta de destino Pix. A menção à poupança no convênio Unimed Lavras `046` não comprova a forma de gerá-la no perfil de transferências `042`.

A composição reutiliza os geradores e a estrutura multilote do [provedor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas). A combinação de modalidades, inclusive perfis explícitos de Pix, arrecadação e tributos, deve ser confirmada e homologada com o convênio Unicred. [Testes](../tests/test_pagfor_unicred_multilot.py)

Para o formato de identificação nos perfis 103/042, consulte [CNPJ alfanumérico Unicred](pagfor-unicred-cnpj-alfanumerico.md).
