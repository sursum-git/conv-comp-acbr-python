# TED Sicredi por ISPB — desenho

## Objetivo

Converter a rota atual Sicredi de TED por ISPB para o perfil `748/089/C/20/41/045`, incluindo inclusão, retorno e exclusão.

## Contrato

- Recebe `AccountPayment` com `transfer_method="TED"`, finalidade TED aceita e `account_layout="current_089_045"`.
- TED por COMPE continua sendo `clearing_house_code="018"`, sem ISPB e com B.233–240 em branco.
- TED por ISPB usa `clearing_house_code="888"`, banco externo diferente de `748`, agência e conta identificáveis e `ispb` numérico de oito posições diferente de zero.
- O A preserva banco/agência/conta em A.21–43 e grava `888` em A.18–20. O B mantém B.227–232 em branco e leva o ISPB em B.233–240.
- O ISPB `00000000` é rejeitado para manter a semântica da rota TED/ISPB e a paridade com o escritor ACBr, que só grava `CodigoISPB` positivo. Para Banco do Brasil, use COMPE `001` e câmara `018`.
- Não altera o perfil legado `082/042`.

## Retorno e exclusão

- O leitor reconhece forma `41` com `018` e B final em branco, ou `888` e B.233–240 numérico não zerado.
- A baixa preserva os mesmos controles já usados para TED: produção, ocorrência, valores, datas, A/B/Z e autenticação válidos.
- A exclusão valida e preserva o B ISPB, trocando apenas A.15–17 para `999`.

## Evidências

- [Guia PagFor Sicredi, G015](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor): TED por ISPB usa câmara `888` e o ISPB no segmento B.
- [Writer Sicredi do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas): preserva banco do favorecido no A e grava `CodigoISPB` no final do B.

## Limite

A serialização e os testes locais não substituem homologação de inclusão, retorno e exclusão no convênio Sicredi.
