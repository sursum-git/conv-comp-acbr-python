# Seleção do leitor de retorno misto

`get_pagfor_mixed_return_reader` seleciona, pelo código COMPE de três dígitos,
o leitor financeiro misto já disponível. A função devolve o leitor nativo: não
lê o arquivo, não escolhe o ambiente e não altera a conciliação.

```python
from pagfor import get_pagfor_mixed_return_reader

ler_retorno = get_pagfor_mixed_return_reader("341")
resultado = ler_retorno(conteudo, production=True)
```

Informe `production=True` apenas quando o leitor selecionado aceitar esse
parâmetro e o arquivo vier de produção confirmada. Os parâmetros e os tipos de
resultado variam entre bancos: por exemplo, Banrisul também usa `payment_file`,
e o BB determina o processamento pelos indicadores do próprio arquivo, sem
parâmetro `production`.

No Banrisul, a baixa exige `production=True` e `payment_file=True`. No BB, o
leitor pode indicar `is_settled=True` pelos controles do próprio retorno; o ERP
deve confirmar o canal de recebimento e a empresa antes de aplicar a baixa.

Inter (`077`) e Sicredi (`748`) exigem a escolha explícita do leiaute:

```python
ler_atual = get_pagfor_mixed_return_reader("077", profile="current")
ler_legado = get_pagfor_mixed_return_reader("748", profile="legacy")
```

Os perfis Inter correspondem aos arquivos atual `107` e legado `103`; os
perfis Sicredi, ao atual `089` e legado `082`.

Para HSBC legado (`269`), selecione `profile="legacy"` e passe
`layout="acbr_compatibility"` ao leitor retornado:

```python
ler_hsbc = get_pagfor_mixed_return_reader("269", profile="legacy")
resultado_hsbc = ler_hsbc(conteudo, layout="acbr_compatibility")
```

Os outros leitores mistos não aceitam `profile`. Código inválido ou sem leitor
misto gera `ValueError`.

Esta seleção não cobre todos os formatos especiais: captura DDA usa leitores
próprios; Pix CECRED/Ailos usa leitor separado; e folha Safra usa
`parse_safra_payroll_return`. O leitor misto Sicredi legado também não inclui
folha. Consulte a [matriz de cobertura](pagfor-cobertura.md)
para as modalidades e perfis aceitos por cada leitor. A leitura e suas regras
de baixa não substituem conferência da empresa nem homologação bancária.
