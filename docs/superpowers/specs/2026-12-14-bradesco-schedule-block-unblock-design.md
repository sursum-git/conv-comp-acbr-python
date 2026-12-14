# Bloqueio e liberação de agendamentos Bradesco — desenho técnico

## Objetivo

Converter para a API Python as instruções ACBr de alteração de pagamento
liberado para bloqueado (`510`) e bloqueado para liberado (`511`) do
Multipag Bradesco.

## Fonte e contrato

O Multipag v6 lista bloqueio/liberação como eventos de pagamentos para os
segmentos A e J. G060 define tipo de movimento `5` como alteração; G061
define as instruções `10` e `11`. O escritor CNAB240 do ACBr grava o tipo
e a instrução diretamente nos bytes 15–17 de A e J, e a tabela de conversão
ACBr associa esses valores às instruções de bloqueio/liberação.

`BradescoScheduleInstruction` passa a aceitar `action="block"` e
`action="unblock"`. Para um `AccountPayment` ou `BoletoPayment`
convencional, o gerador deve:

- produzir somente o registro principal A ou J, como já faz na manutenção;
- gravar `510` para bloqueio e `511` para liberação;
- substituir o Nosso Número pelo identificador retornado do banco;
- preservar todos os demais bytes da inclusão, inclusive valor, data,
  referência e trailers;
- rejeitar `new_payment_date`, pois não há reagendamento nessa operação.

## Limites deliberados

- Pix e FGTS permanecem sem manutenção. Boleto Pix também permanece fora da
  manutenção Bradesco.
- N e O aceitam somente o cancelamento já existente. O manual só associa
  bloqueio/liberação aos segmentos A e J.
- Não são incluídos novos modelos nem chamadas bancárias; o arquivo ainda
  exige homologação do convênio antes de produção.

## Estratégia de validação

Testes posicionais devem cobrir crédito em conta, TED, DOC, boleto próprio e
de outro banco, nas duas ações. Eles devem comparar todo o registro original
fora sequencial, movimento e Nosso Número, conferir os trailers e provar que
data nova ou modalidades não permitidas abortam a remessa sem saída parcial.
