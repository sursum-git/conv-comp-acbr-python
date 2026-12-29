# Manutenção de Pix Santander

Para bloquear ou desbloquear um Pix agendado, envolva o pagamento original e
o Nosso Número recebido do Santander em `SantanderScheduleInstruction`. É
necessário habilitar explicitamente o perfil de compatibilidade:

```python
from pagfor import SantanderScheduleInstruction

instrucao = SantanderScheduleInstruction(
    pagamento_original, "NUMERO-DO-BANCO", "block", pix_maintenance_profile="structural",
)
# Inclua instrucao em PaymentRemittance e chame SantanderPagForGenerator.generate.
```

`action="unblock"` solicita desbloqueio. O mesmo gerador atende lotes com
várias instruções e `generate_batches` combina lotes. São preservados os
dados e complementos que o gerador produz para Pix por chave ou dados
bancários (A/B e C quando aplicável), QR estático A/B e QR da forma 47 J/J52.
Na forma 47, o manual apresenta especificamente o QR dinâmico; outras
variantes dependem da confirmação do convênio. Em A ou J, as posições 15–17
recebem `510` ou `511`, e o Nosso Número ocupa o mesmo campo usado pelo banco
para identificar a manutenção. Os totais continuam a refletir os pagamentos
originais. O Nosso Número precisa ser informado e não pode se repetir no lote.

O writer Santander do ACBr deixa em branco J.203–240, enquanto o manual
identifica J.203–222 como Número do Documento Banco e G017 como chave para
manutenção. Esta implementação preenche o campo para manutenção de QR 47;
portanto, não reproduz literalmente o writer ACBr nessa posição.

O manual relaciona os campos de movimento Pix às notas G011/G012 e G017,
mas não traz exemplo específico de bloqueio Pix ou de manutenção dos
complementos B/C/J52. O perfil é, portanto, estrutural: confirme as regras do
convênio e homologue remessa e retorno antes de utilizá-lo. A exclusão Pix
`999` permanece indisponível porque G012 não confirma a instrução `99`.

O QR também aceita [CNPJ alfanumérico nas inscrições do J52](pagfor-santander-qr-cnpj-alfanumerico.md), sujeito à homologação.

[Manual Santander v11.7, Pix e G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=15) · [Nosso Número, G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45) · [Writer ACBr A/J](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L206-L357) · [Testes](../tests/test_pagfor_santander_pix_schedule.py)
