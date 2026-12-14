# Pix Bradesco por chave CPF/CNPJ — desenho técnico

## Objetivo

Converter a variante ACBr de transferência Pix Bradesco por chave CPF/CNPJ
(`G100=03`), hoje bloqueada artificialmente no adaptador Python.

## Fonte e contrato

O Multipag Bradesco v6 define `03` como a forma de iniciação para chave
Pix CPF/CNPJ. O segmento A mantém a Informação 2: CPF/CNPJ do favorecido
(14 posições), ISPB (8) e tipo da conta (2). No B, a estrutura comum leva
iniciação, inscrição, TXID, mensagem e área de chave.

O escritor ACBr em `PagFor.Bradesco.GravarTxtRemessa.pas` grava
`PixTipoChave`, inscrição, TXID, mensagem e `PixChave` para toda chave
Pix não vazia, incluindo CPF/CNPJ. O helper Python `_transfer_b_fields()`
já reproduz exatamente essa estrutura e valida que a chave CPF/CNPJ coincide
com a inscrição do favorecido.

O manual lista explicitamente o preenchimento de B.128–226 para os tipos
01/02/04 e omite 03. Por isso esta variante é paridade ACBr, não confirmação
de aceitação bancária: precisa de homologação do convênio.

Fontes: [Multipag Bradesco G100/G101](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=98) · [writer ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L197-L207).

## Escopo

- Aceitar `PixTransferPayment.pix_key` igual ao CPF ou CNPJ de
  `Beneficiary.tax_id` no Bradesco.
- Gerar `B03` e gravar a chave nas posições B.128–226, como o ACBr.
- Manter conta completa, ISPB de oito dígitos, tipo de conta, TXID e mensagem
  obrigatoriamente sujeitos às mesmas validações da transferência Pix atual.
- Manter a rejeição de chave CPF/CNPJ diferente da inscrição do favorecido.

## Fora de escopo

- Pix sem conta de destino, ISPB ausente, segmento C e alteração do retorno.
- Alterações em outros bancos ou no formato B05 por dados bancários.

## Risco conhecido

Antes de produção, homologar o arquivo `089/C/20/45/045` com o convênio
Bradesco, pois o manual não detalha expressamente B.128–226 para `G100=03`.
