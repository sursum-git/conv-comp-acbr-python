# Manutenção de Ordem de Pagamento Banrisul

`BanrisulOrderScheduleInstruction` envolve a `BanrisulOrderPayment` original e informa `action="reschedule"` com `new_payment_date`, ou `action="cancel"`. Passe as instruções em `PaymentRemittance.payments` a `BanrisulPagForGenerator().generate_order_maintenance`, com `original_agreement_code` igual ao convênio da inclusão e `last_file_sequence` igual ao último NSA enviado. A remessa deve usar o NSA seguinte.

```python
from datetime import date
from pagfor import BanrisulOrderScheduleInstruction

instrucao = BanrisulOrderScheduleInstruction(op_original, "reschedule", date(2027, 1, 8))
# Inclua instrucao na remessa e chame generate_order_maintenance.
```

O arquivo usa `041/107/C/20/10/107`; cada OP gera A/B com movimento `519` ou `999` em A, preservando a referência e os demais dados originais. O trailer conta os dois registros e soma o valor original da OP, pois o manual não distingue o total dessas instruções. No multilote, selecione `operations=("maintain_order", ...)`; referências repetidas em lotes de manutenção são recusadas.

O manual G061 admite instruções `19` e `99` para OP. O segmento A descreve Nosso Número em 135–154 como campo de retorno, enquanto G043 o descreve genericamente como identificador de manutenção. Por isso, esta rota deixa o campo em branco como na remessa original: a chave efetiva para localizar a OP, o envio de B, a soma do trailer e o uso de referências devem ser confirmados no convênio. A biblioteca não consulta a inclusão nem verifica se a OP foi sacada. Homologue a operação e seu retorno antes de produção; a leitura da OP permanece para conferência sem baixa automática.

[Manual Banrisul BRR, A/B](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=13) · [G043 e G061](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=39) · [Testes](../tests/test_pagfor_banrisul_order_maintenance.py)
