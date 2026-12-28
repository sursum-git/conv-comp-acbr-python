# Ocorrência BS no retorno Sicoob

Nos retornos Sicoob em conta, o campo `requires_statement_review` é `True` quando o segmento A de uma transferência não Pix do serviço `20` contém a ocorrência `BS`. O código continua em `occurrences` e o lançamento permanece sem baixa automática. Use a sinalização para solicitar conferência do extrato antes de decidir o que fazer com o pagamento.

```python
from pagfor import parse_sicoob_return

retorno = parse_sicoob_return(conteudo, production=True)
for lote in retorno.batches:
    for pagamento in lote.payments:
        if getattr(pagamento, "requires_statement_review", False):
            print(pagamento.payer_reference, "conferir no extrato")
```

Segundo comunicado do Sicoob reproduzido pelo Projeto ACBr, `BS` indica análise de segurança e o retorno CNAB não é atualizado após sua conclusão; a conferência no extrato evita duplicidade. O comunicado afirma que esse comportamento não se aplica ao Pix. A interpretação automática está limitada ao segmento A de transferências não Pix no serviço `20`: não atribui significado a `BS` em folha, Pix, boletos, tributos ou outros segmentos. A sinalização não consulta o extrato e não determina se houve pagamento. Confirme o comportamento com a cooperativa e os retornos do convênio. [Comunicado reproduzido pelo Projeto ACBr](https://www.projetoacbr.com.br/forum/topic/91536-aten%C3%A7%C3%A3o-sicoob-notificando-altera%C3%A7%C3%A3o-arquivo-de-retorno-de-remessa-cnab-240-%E2%80%93-pagamentos-e-transfer%C3%AAncias/)
