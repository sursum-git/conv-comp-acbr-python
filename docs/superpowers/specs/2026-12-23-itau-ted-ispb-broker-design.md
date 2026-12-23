# TED Itaú por ISPB para corretora

## Escopo

O adaptador Itaú passa a aceitar a rota que o escritor ACBr já serializa para
TED de corretora. A API pública continua sendo `AccountPayment`; não há uma
nova classe pública.

- `transfer_method="TED"`;
- `clearing_house_code="888"`;
- `transfer_code` de cinco dígitos;
- `ispb` numérico de oito posições, inclusive `00000000` quando for o ISPB
  válido do participante;
- `Beneficiary` em conta corrente estruturada (`account_type=None` ou `"01"`),
  sem `payment_account_number`.

O mesmo CPF/CNPJ da empresa seleciona a forma `43`; os demais selecionam `41`.
O arquivo permanece `081`, lote `C/20/41|43/040`, com A e B convencionais.

## Serialização e retorno

O A recebe câmara `888` em 18--20, banco/agência/conta do favorecido em
21--43, ISPB em 105--112 e sete zeros em 113--119. A finalidade TED fica em
220--224. O B convencional não recebe ISPB em 233--240, reproduzindo o writer
ACBr que usa a rota A.

O retorno de câmara `888` continua estruturado para conferência e nunca marca
baixa automática. A cauda de B é preservada como conteúdo bruto e não é lida
como ocorrência nessa câmara.

## Limites deliberados

TED para conta de pagamento não entra neste escopo. O manual a remete à nota
de identificação de transferência, mas `PG` é descrito ali para Pix; o escritor
ACBr Itaú atual não emite `PG` quando grava a TED por ISPB. Não inferir uma rota
de corretora pela finalidade, nem misturar a rota com Pix ou TED convencional.

## Evidências

- [Manual SISPAG v086.2: segmento A](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=15)
  e [nota 35](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=69)
  documentam câmara/ISPB para TED especial.
- [Writer Itaú do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)
  grava `CodigoISPB` no segmento A.
- Os testes posicionais cobrem formas 41/43, A.105--119, B em branco,
  rejeições atômicas e retorno manual.
