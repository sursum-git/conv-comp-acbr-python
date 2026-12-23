# PagFor — Pix Banrisul B05 por ISPB

## Intenção

Adicionar ao Pix por dados bancários (`B05`) a rota BanriPag que identifica a
instituição favorecida por ISPB, sem alterar a rota COMPE já publicada.

## Contrato

`PixTransferPayment` com `pix_key=None`, `Beneficiary`, conta válida e
`ispb` explícito de oito dígitos não zero gera o mesmo lote
`041/107/C/20/45/107`, com:

| Campo | Sem ISPB | Com ISPB |
| --- | --- | --- |
| A.18--20, câmara | `009` | `888` |
| A.21--23, banco favorecido | COMPE | COMPE informado |
| A.24--43 | agência, conta e DVs | agência, conta e DVs |
| B.233--240 | branco | ISPB |

O COMPE continua obrigatório e diferente de zero. A especificação BanriPag
não autoriza a biblioteca a inferir `000` em A.21--23 para uma instituição
sem COMPE; isso depende de orientação contratual e homologação.

O cancelamento de transferência reusa a mesma serialização: troca apenas
`A.15--17` por `999` e preserva integralmente o B05/ISPB.

## Fora de escopo

- Definir convenção para instituição sem COMPE.
- Transmissão, aceite ou baixa automática de retorno Pix.
- Alteração ou baixa de agendamento.

## Evidência e verificação

O [layout BanriPag de 29/01/2025](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=19)
descreve B05, a câmara `888` para Pix por ISPB e o campo B.233--240. Os
testes posicionais cobrem COMPE, ISPB, ISPB inválido, COMPE zero e
cancelamento.
