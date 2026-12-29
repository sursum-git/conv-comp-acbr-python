# Manutenção de FGTS Santander

Para bloquear ou desbloquear um FGTS 0181 já agendado, informe a guia original
e o Nosso Número recebido do banco:

```python
from pagfor import SantanderScheduleInstruction

instrucao = SantanderScheduleInstruction(
    guia_fgts_original, "NUMERO-DO-BANCO", "block", fgts_maintenance_profile="structural",
)
# Coloque instrucao em PaymentRemittance e use SantanderPagForGenerator.generate.
```

`action="unblock"` solicita o desbloqueio. São aceitos os recolhimentos
recursal 418 e filantrópico 604 disponíveis na inclusão FGTS Santander. O
segmento O preserva a guia e recebe movimento `510` ou `511` e o Nosso Número
nas posições 143–162; o segmento W1 original permanece inalterado. O total
do lote conta cada guia uma vez. O Nosso Número precisa ser informado e único
no lote; a integração deve verificar duplicidades entre lotes e arquivos.
Inclusões e manutenções exigem lotes separados, que podem ser combinados com
`generate_batches`. Exclusão `999` não está disponível neste perfil.

O manual vincula os campos do segmento O às notas G011/G012 e G017 e exige W1
para esses recolhimentos, mas não exemplifica manutenção de FGTS nem confirma
se o W1 original deve acompanhar a instrução. Esta implementação é uma
estrutura para homologação, não comprova aceitação bancária. O retorno O/W1
continua disponível para conferência e não dá baixa automaticamente.

O W1 Python usa 240 posições conforme o manual Santander. Na revisão ACBr
consultada, a soma estática das larguras dos campos do ramo `PagFGTS` de
`GeraSegmentoW` resulta em 242 posições: o código inclui duas posições de
identificador antes dos campos FGTS. O Delphi não foi executado nessa análise;
não há alegação de reprodução literal desse ramo.

[Manual Santander, O](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=34) · [W1 FGTS](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=30) · [G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45) · [Writer ACBr W](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L988-L1016) · [Testes](../tests/test_pagfor_santander_fgts_maintenance.py)
