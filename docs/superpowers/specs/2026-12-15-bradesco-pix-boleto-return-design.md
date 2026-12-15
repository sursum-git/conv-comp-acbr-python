# Retorno Pix QR de boletos Bradesco — desenho técnico

## Objetivo

Estruturar o segmento J52 Pix dos retornos Multipag Bradesco `089/C/20/47/040` para que o integrador receba a URL ou chave Pix e o TXID, sem prometer baixa automática.

## Contexto e limites

O leitor atual aceita a forma `47`, mas deixa o J52 somente em `raw_j52`. O manual Multipag v6 define no J52 Pix: devedor nas posições 20–75, favorecido 76–131, URL/chave 132–210 e TXID 211–240. O retorno de confirmação de agendamento usa J/J52/5; o de efetivação pode usar J/Z. Portanto, J52 será interpretado quando existir, mas não será exigido para aceitar uma efetivação.

Não fazem parte deste incremento: gerar remessas, alterar a interpretação dos boletos das formas 30/31, reconhecer automaticamente o estado de liquidação do Pix, nem homologar o convênio.

## Abordagens consideradas

1. Manter somente `raw_j52`: não entrega os campos necessários ao ERP.
2. Reutilizar `BradescoBoletoReturnJ52`: mistura o sacador/avalista convencional com os campos Pix e induz leitura incorreta.
3. Criar `BradescoBoletoReturnPixJ52` explícito: separa os layouts, preserva compatibilidade e espelha o contrato do manual. Esta é a abordagem adotada.

## Contrato público

`BradescoBoletoReturnPayment` receberá, ao final dos campos existentes, `pix_j52: BradescoBoletoReturnPixJ52 | None = None`.

`BradescoBoletoReturnPixJ52` terá `sequence`, `payer`, `beneficiary`, `pix_key` e `pix_txid`. Ambos os textos terão apenas o preenchimento à direita removido. `raw_j52` continuará preservando o conteúdo atual, inclusive na forma 47. Em forma 47, `j52` permanece `None`.

O parser aceitará J/Z sem J52 para a confirmação de pagamento e aceitará J/J52 com os complementos opcionais 5/Z quando presentes. A forma 47 continuará sempre com `is_settled=False`, inclusive em arquivos mistos.

## Verificação

Os testes devem provar a leitura de chave estática com TXID vazio, URL dinâmica com TXID de 30 posições, J/Z sem J52, preservação de `raw_j52`, exportação pública, ausência de regressão dos formatos 30/31 e conciliação manual para Pix.

## Fonte

Manual Multipag Bradesco Pix CNAB 240, versão 6, julho de 2023: J52 Pix, páginas 15 e 27; G102, página 100.
