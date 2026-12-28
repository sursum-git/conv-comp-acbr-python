# Manutenção estrutural de DARF Simples e GARE-SP Santander

`SantanderTaxScheduleInstruction` aceita `DarfSimplesPayment` e `GareSpPayment` somente com `acbr_compatibility=True`. Informe a guia original, o Nosso Número retornado pelo banco e `action="block"`, `"unblock"` ou `"cancel"`. Gere o lote com `SantanderPagForGenerator().generate(remessa)`.

```python
from pagfor import SantanderTaxScheduleInstruction

instrucao = SantanderTaxScheduleInstruction(
    guia_original, "NUMERO-DO-BANCO", "cancel", acbr_compatibility=True,
)
# Coloque instrucao em PaymentRemittance.payments.
```

O perfil gera N3 para DARF Simples (`C/22/18/030`) ou N4 para GARE-SP ICMS, DR ou ITCMD (`C/22/22|23|24/030`). A instrução grava, respectivamente, movimento `510`, `511` ou `999` nas posições 15–17 e o Nosso Número nas posições 38–57; o restante da guia e o total financeiro são preservados. Se a guia original já informar Nosso Número, ele deve coincidir com o número da instrução. Guias de tipos ou formas diferentes exigem lotes separados; `generate_batches` compõe lotes válidos no mesmo arquivo.

Esta opção reproduz a estrutura do writer ACBr e não comprova aceite bancário. O manual Santander consultado informa a retirada do serviço GARE-SP, não lista DARF Simples no N3 e não confirma explicitamente a instrução `99`; portanto confirme previamente a disponibilidade, a identificação do agendamento e homologue cada comando com o convênio. A biblioteca não consulta a inclusão original nem determina se a guia já foi paga. O perfil federal bancário `010` não se aplica a estas guias.

[Writer N genérico ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L630-L805) · [Versões do writer Santander](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L128-L147) · [Manual Santander, N e G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=27) · [Testes](../tests/test_pagfor_santander_historical_tax_schedule.py)
