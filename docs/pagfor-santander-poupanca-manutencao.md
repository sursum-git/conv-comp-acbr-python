# Manutenção de poupança Santander

Para bloquear, desbloquear ou solicitar a exclusão de um crédito em poupança Santander já agendado, use `SantanderScheduleInstruction(pagamento_original, nosso_numero, action)` com `action="block"`, `"unblock"` ou `"cancel"`. O favorecido deve ter `BankAccount.account_type="03"`; o Nosso Número recebido do banco é obrigatório e único no lote. A remessa mantém a forma `05`, os dados, os complementos B opcionais e o valor original no trailer. O segmento A recebe respectivamente `510`, `511` ou `999`, e o identificador vai nas posições 135–154.

O [manual Santander v11.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=9) apresenta conta corrente e poupança no mesmo leiaute A/B e lista bloqueio e desbloqueio em G011/G012. O [writer Santander ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L205-L263) serializa movimento, instrução e Nosso Número no A, e a [conversão ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas) associa exclusão à instrução `99`.

O manual não exemplifica esses comandos especificamente na forma `05`, e a tabela G012 consultada não lista a instrução `99`. A composição da exclusão é, portanto, compatibilidade estrutural com o ACBr; confirme os comandos e homologue remessa e retorno com o convênio antes do uso em produção. Referências entre lotes distintos não são verificadas.

[Testes](../tests/test_pagfor_santander_savings_schedule.py)
