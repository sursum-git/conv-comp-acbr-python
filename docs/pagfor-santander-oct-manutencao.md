# Manutenção de OCT Santander

Para bloquear ou desbloquear uma ordem de crédito por teleprocessamento (OCT)
agendada, informe o pagamento original e o Nosso Número recebido do banco:

```python
from pagfor import SantanderScheduleInstruction

instrucao = SantanderScheduleInstruction(
    oct_original, "NUMERO-DO-BANCO", "block", oct_maintenance_profile="structural",
)
# Coloque instrucao em PaymentRemittance e use SantanderPagForGenerator.generate.
```

`action="unblock"` solicita desbloqueio. As instruções podem ser reunidas em
um lote exclusivo e combinadas com outros lotes em `generate_batches`. O
segmento I preserva os dados da ordem: posições 15–17 recebem `510` ou `511`,
e 156–175 recebem o Nosso Número. O total do lote mantém os valores originais.
O número precisa ser informado e deve ser único no lote; cabe à integração
verificar duplicidades entre lotes e arquivos. Inclusões e instruções devem
estar em lotes separados. A exclusão `999` não está disponível nesse perfil.

O manual Santander vincula os campos do segmento I às notas G011/G012 sobre
movimento e instrução e à G017 sobre a identificação usada em manutenções.
Ele não apresenta um exemplo específico de bloqueio ou desbloqueio de OCT:
o perfil é estrutural e sua aceitação depende do convênio e de homologação.
A inclusão e o retorno OCT já existentes não foram alterados. A revisão ACBr
consultada não possui geração do segmento I no writer Santander nem na base;
esta implementação segue o manual bancário e não é uma conversão direta de I.

[Manual Santander v11.7, segmento I](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=19) · [Notas G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [Nosso Número G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45) · [Writer ACBr Santander](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas) · [Writer ACBr base](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes](../tests/test_pagfor_santander_oct_maintenance.py)
