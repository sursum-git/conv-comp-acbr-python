# Manutenção de arrecadação Santander

Para solicitar bloqueio, desbloqueio ou exclusão de um pagamento de concessionária já agendado, envolva o `ConcessionPayment` original em `SantanderScheduleInstruction`. Informe no `our_number` da instrução o número de 20 posições retornado pelo banco; o `our_number` do pagamento original deve ficar vazio. Use `block`, `unblock` ou `cancel` como ação e gere a remessa com `SantanderPagForGenerator().generate(remessa)`.

```python
from pagfor import SantanderScheduleInstruction

instrucao = SantanderScheduleInstruction(pagamento_original, "NUMERO-DO-BANCO", "block")
# Inclua instrucao em PaymentRemittance.payments.
```

O segmento O preserva os dados originais, escreve `510`, `511` ou `999` nas posições 15–17 e o número bancário em 143–162. O lote é `C/22/11/010` conforme o manual Santander, enquanto a inclusão existente usa o perfil `030` do ACBr. O total do lote soma os valores dos segmentos O, conforme G021. Lotes de manutenção podem ser compostos com `generate_batches`; cada lote deve conter somente inclusões ou somente instruções da mesma modalidade.

O escritor genérico ACBr aceita movimento de exclusão `9` com instrução `99` no O, mas a tabela G012 do Santander não confirma explicitamente a instrução `99`. A aceitação de cada operação, o uso do número retornado e a compatibilidade com inclusões no perfil `030` precisam ser homologados com o banco antes da produção. FGTS com W1 não está incluído nesta manutenção.

[Manual Santander, O e lote](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=33) · [Notas G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [Nota G021](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=46) · [O genérico do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L969) · [Códigos de movimento do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas) · [Testes](../tests/test_pagfor_santander_concession_schedule.py)
