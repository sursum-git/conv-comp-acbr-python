# DDA por boleto na Ailos — design

## Objetivo

Permitir que uma mesma remessa de boletos CECRED/Ailos grave o segmento J53
somente para os títulos que possuem vínculo DDA, sem alterar o contrato
legado que usa `CecredPagForGenerator.generate(..., dda=True)`.

## Contrato público

Adicionar `dda_linked: bool = False` ao final de
`pagfor.BoletoPayment`. A posição no final preserva chamadas posicionais
existentes.

No adaptador CECRED:

- `payment.dda_linked=True` inclui J53 para aquele boleto quando
  `dda=False` ou omitido;
- `dda=True` mantém o comportamento legado: inclui exatamente um J53 para
  cada boleto do lote, ignorando o valor individual somente para a decisão de
  inclusão;
- a inclusão efetiva é `dda or payment.dda_linked`;
- o campo é validado como `bool` estrito no adaptador CECRED, inclusive
  quando `dda=True`. Valor inválido retorna `invalid_field`, campo
  `dda_linked`, referência `payer_reference` e nenhum conteúdo;
- `dda=True` continua exigindo um lote de boletos.

O campo é uma informação semântica genérica no modelo, mas somente o
adaptador Ailos a interpreta nesta entrega. Os demais adaptadores não mudam
de comportamento.

## Leiaute e contagem

Para cada título vinculado, a ordem física é `J → J52 → J53`. O J53 usa:

| Posições | Conteúdo |
| --- | --- |
| 14–19 | `J 0053` |
| 20–75 | pagador final: `remittance.company` |
| 76–131 | agregador/pagador original: `BoletoPayment.payer` |
| 132–240 | espaços |

Os sequenciais físicos são contíguos. Para `n` boletos e `k` J53
efetivos, o lote contém `2*n + k` detalhes físicos e deve respeitar
`2*n + k <= 99_999`. Os trailers usam essa contagem física, mas o total
financeiro soma `payment_amount` apenas uma vez por boleto. A violação do
limite retorna `invalid_field` em `payments` antes de serializar.

Exemplos de fronteira:

- 49.999 boletos com um J53: 99.999 detalhes, aceito;
- 49.999 boletos com dois J53: 100.000 detalhes, rejeitado;
- o lote legado com J53 em todos os títulos continua limitado a 33.333.

## Compatibilidade e limites de escopo

O resultado de um lote legado com `dda=True` deve continuar byte a byte
compatível. Não serão incluídos Pix, captura DDA, segmento O, retorno, nem
novos bancos nesta alteração.

A Ailos orienta o uso do vínculo por boleto. O exemplo `--dda-misto`
gera dois boletos da mesma forma, com J53 apenas para o primeiro. O lote
misto requer homologação do convênio com a Ailos antes do uso em produção.
O formato e a ordem do J53 seguem o escritor do ACBr e o CNAB 240 FEBRABAN.

## Evidências

- [Orientação Ailos sobre vínculo DDA](https://www.ailos.coop.br/releases/mudanca-no-pagamento-por-arquivo)
- [Escritor J/J52/J53 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L493-L627)
- [CNAB 240 FEBRABAN, segmento J53](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=33)
