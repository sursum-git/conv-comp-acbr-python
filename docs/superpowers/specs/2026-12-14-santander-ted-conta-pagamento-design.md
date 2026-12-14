# TED Santander para conta de pagamento — desenho

## Objetivo

Converter para Python a rota Santander de TED para conta de pagamento: lote
`C/23/03/031`, com segmentos físicos `A`, `B` e `C`, já prevista pelo
ACBr e detalhada no manual público Santander v11.7.

## Entrada pública

`BankAccount` receberá `payment_account_number: str | None = None` como
último campo. A rota é ativada somente para `AccountPayment` cujo favorecido
tenha `account_type="02"`, TED (`transfer_method="TED"`), câmara `018`, banco
externo e número de conta de pagamento de exatamente 20 dígitos.

`account_number` continua a representar exclusivamente a conta bancária
convencional de 12 posições. Na rota de conta de pagamento ele não será lido
nem validado.

## Remessa

- O cabeçalho de lote será serviço `23`, forma `03`, versão `031`.
- A conserva os dados TED usuais, mas usa `00000` em A.24–28, branco em
  A.29, doze zeros em A.30–41 e brancos em A.42–43.
- B continua sendo a identificação TED convencional do favorecido.
- C usa sequência física própria, três brancos em C.15–17, 110 zeros em
  C.18–127, `payment_account_number` em C.128–147 e brancos até C.240.
- A, B e C têm sequências físicas consecutivas. O ACBr atual repete a
  sequência de B em C; a conversão segue G004 do manual, que exige sequência
  crescente por registro físico.
- O lote aceita no máximo 33.333 pagamentos, pois cada pagamento ocupa três
  detalhes e o CNAB limita o sequencial a 99.999.
- TED convencional (`C/20`) e TED para conta de pagamento (`C/23`) não podem
  compartilhar o mesmo lote. Pix, DOC, ISPB e instruções de manutenção ficam
  fora deste perfil.

## Retorno

`parse_santander_account_return` aceitará `C/23/03/031` como grupos físicos
`A → B → C → Z?`. O resultado exporá o serviço do lote, o número creditado
de C.128–147 e o complemento C bruto. B e C serão obrigatórios nessa rota.
Mesmo em retorno de produção consistente, `is_settled` permanecerá `False`:
a baixa automática dependerá de arquivo homologado do convênio.

## Compatibilidade e limites

- O novo atributo de `BankAccount` fica após os campos existentes para manter
  construções posicionais compatíveis.
- O comportamento existente de crédito em conta, TED convencional, Pix,
  boleto, tributos e retorno `C/20` não muda.
- O Santander precisa homologar o convênio antes de uso em produção.

## Evidências

O [manual Santander YLEC_2403 v11.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=11)
define a rota de conta de pagamento, os segmentos A/B/C, os campos de C e o
serviço 23. A regra de sequenciamento G004 aparece na
[página 40](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=40).
O [writer CNAB240 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas)
escreve o segmento C, mas repete nele o sequencial de B; essa divergência não
será reproduzida.
