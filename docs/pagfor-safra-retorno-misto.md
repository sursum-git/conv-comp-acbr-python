# Safra: retorno financeiro com múltiplos lotes

`parse_safra_return(conteudo)` lê, no mesmo arquivo 103, os lotes de conta, boleto (inclusive QR Pix quando reconhecido pelo leitor individual), arrecadação e tributos dos perfis ACBr já implementados. `batches` preserva a ordem física e `batch_types` identifica cada modalidade (`account`, `boleto`, `concession` ou `tax`).

```python
from pagfor import parse_safra_return

retorno = parse_safra_return(conteudo_em_bytes)
for modalidade, lote in zip(retorno.batch_types, retorno.batches):
    for pagamento in lote.payments:
        print(modalidade, pagamento.payer_reference, pagamento.is_settled)
```

O leitor aceita um marcador Ctrl-Z final opcional, como os leitores Safra individuais. Valida banco, versão 103, tipo e sequência do arquivo, estrutura e numeração dos lotes e registros, e contagens dos trailers. `batch_total_matches` compara os totais do lote aos valores previstos, quando possível. `duplicate_references` indica referências da empresa ou do banco repetidas em todo o arquivo, com número de lote e sequência física; referências vazias ou apenas zeros são ignoradas. Essas repetições são um alerta para conferência e não provam pagamento duplicado.

Todos os pagamentos ficam com `is_settled=False`: a leitura não representa confirmação ou liquidação. Os perfis de arrecadação e tributos seguem compatibilidade estrutural com ACBr; os detalhes e a combinação de modalidades precisam de homologação bancária. Folha Produto 590 tem leiaute próprio e continua em `parse_safra_payroll_return`.

[Leitor Safra do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Safra.LerTxtRetorno.pas) · [Leitor-base CNAB 240](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas)
