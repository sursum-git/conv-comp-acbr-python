# Bradesco: leitura do retorno de transferência Pix

`parse_bradesco_account_return()` e `parse_bradesco_return()` expõem o primeiro segmento B de um pagamento Pix da forma `45` em `payment.pix`. O objeto contém `initiation`, `txid`, `message`, `key`, `account_type`, `ispb`, `government_unit_code` e `raw_information_12`. Os campos refletem as posições recebidas e não validam a chave ou os dados bancários. O complemento original permanece em `raw_b_complement` e todos os segmentos B permanecem em `raw_b_complements`.

```python
from pagfor import parse_bradesco_return

retorno = parse_bradesco_return(conteudo, production=True)
for lote in retorno.batches:
    if lote.form == "45":
        for pagamento in lote.payments:
            if pagamento.pix is not None:
                print(pagamento.payer_reference, pagamento.pix.initiation, pagamento.pix.key)
```

Para iniciação `05`, `account_type` contém as posições 128–129 e `key` é `None`. Nas iniciações `01` a `04`, `key` contém o campo de 99 posições sem os espaços finais; para `03`, o preenchimento desse campo segue o escritor ACBr e requer homologação, pois a nota G101 não o especifica expressamente. Sem B ou com iniciação desconhecida, `pix` é `None` e os dados brutos continuam disponíveis. Se houver mais de um B, `pix` corresponde ao primeiro.

No segmento Z, `payment.authentication.code` preserva o campo de autenticação que o manual também identifica como possível identificador EndToEnd Pix; a biblioteca não interpreta nem valida esse conteúdo. O retorno permanece para conferência, com `is_settled=False`, até homologação do convênio e de arquivo real.

Fontes: [manual Multipag, segmento B e notas G100/G101](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=19), [Z001](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=107) e [escritor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas).
