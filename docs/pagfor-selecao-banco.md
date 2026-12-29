# Seleção do gerador PagFor por banco

`get_pagfor_generator` recebe o código bancário COMPE com três dígitos e
retorna o gerador nativo correspondente. A seleção não altera os dados da
remessa nem escolhe modalidade, perfil, ambiente ou opções de retorno.

```python
from pagfor import get_pagfor_generator

gerador = get_pagfor_generator("341")  # Itaú
resultado = gerador.generate(remessa)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Para a Caixa, informe a configuração do convênio explicitamente:

```python
from pagfor import CaixaPagForConfig, get_pagfor_generator

config = CaixaPagForConfig(transmission_parameter="07", environment="T")
gerador = get_pagfor_generator("104", caixa_config=config)
```

O parâmetro `"07"` é fictício; use o informado pela Caixa. Para outros
bancos, não passe `caixa_config`. Código desconhecido ou com formato diferente
de três dígitos gera `ValueError`.

| Código | Gerador |
| --- | --- |
| `001` | `PagForGenerator` (Banco do Brasil) |
| `033` | `SantanderPagForGenerator` |
| `041` | `BanrisulPagForGenerator` |
| `077` | `InterPagForGenerator` |
| `085` | `CecredPagForGenerator` (Ailos) |
| `104` | `CaixaPagForGenerator` |
| `133` | `CresolPagForGenerator` |
| `136` | `UnicredCooperativaPagForGenerator` |
| `237` | `BradescoPagForGenerator` |
| `269` | `HsbcPagForGenerator` (perfil legado) |
| `341` | `ItauPagForGenerator` |
| `422` | `SafraPagForGenerator` |
| `748` | `SicrediPagForGenerator` |
| `756` | `SicoobPagForGenerator` |

Os métodos e seus parâmetros continuam sendo os do gerador selecionado.
Consulte a [matriz de cobertura](pagfor-cobertura.md) para as modalidades,
perfis, opções de lote e restrições aplicáveis a cada banco. A função não
seleciona leitores de retorno nem confirma a disponibilidade do convênio.
