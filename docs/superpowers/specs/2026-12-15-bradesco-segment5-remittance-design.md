# Segmento 5 de remessa do Bradesco

## Objetivo

Converter para Python a emissão verificável do segmento `5` do ACBr
PagFor para o Multipag Bradesco. O segmento complementa um pagamento
com lista e horário de débito, dados de documento e, em TED judicial,
os dados específicos do processo.

## Escopo

- Expor `BradescoSegment5` e o invólucro
  `BradescoSegment5Payment`.
- Anexar um único segmento `5` depois de `A/B/C*` em pagamentos em
  conta e depois de `J/J52/J53?` em boleto de outro banco.
- Preservar a ordem física, os totais financeiros e os trailers.
- Permitir o invólucro externo de `BradescoRetentionPayment`, para
  produzir `A, B, C*, 5` sem duplicar a serialização de retenções.
- Validar cada faixa do leiaute e permitir os campos judiciais somente
  em TED com finalidade `00100`.

O boleto deve ser convencional e de outro banco (forma `31`). Pix,
boleto Bradesco próprio (forma `30`), concessionária, FGTS, tributos,
manutenção e o perfil DARJ ACBr ficam fora deste recorte: o writer
Delphi não produz uma linha `5` válida para essas combinações.

## Abordagens consideradas

1. Acrescentar campos diretamente a todos os tipos de pagamento.
   Rejeitada: poluiria modelos genéricos com campos exclusivos do
   Bradesco e permitiria habilitação acidental em bancos incompatíveis.
2. Criar um escritor genérico de segmento `5` para qualquer modalidade.
   Rejeitada: embora o manual liste possibilidades mais amplas, o
   caminho efetivo do ACBr só forma linhas completas para conta e título
   de outro banco; ampliar isso seria uma inferência bancária.
3. Criar um complemento Bradesco explícito e opt-in. Escolhida: mantém
   a API atual intacta, reproduz o caminho funcional do ACBr e isola o
   contrato que ainda depende de homologação.

## Contrato público

`BradescoSegment5` contém os campos físicos 18--205: lista de débito,
horário, códigos de extrato, uso da empresa, documento e os campos
opcionais de TED judicial. `BradescoSegment5Payment(payment, segment_5)`
transporta o pagamento original sem modificar seus campos.

O invólucro aceita `AccountPayment`, `BoletoPayment` convencional ou
`BradescoRetentionPayment`. Em conta, os formatos já suportados são
`01` e `03`; em boleto a emissão exige forma `31`. DDA continua usando
o J53 já existente e o `5` é emitido depois dele.

## Serialização e validação

O escritor específico monta as posições 1--240 com banco/lote/
sequência, segmento `5`, campos comuns e cauda adequada à modalidade.
Em conta, a cauda reserva os três campos judiciais; em título externo,
as posições 136--230 permanecem em branco. O PIS/PASEP judicial é
numérico e preenchido com zeros à esquerda. Um campo judicial fora de
TED `00100`, uma forma incompatível ou um complemento vazio resulta em
erro atômico.

A pré-validação conta detalhes físicos antes de gerar cabeçalhos. Assim
`A/B/C*/5` e `J/J52/J53?/5` nunca ultrapassam 99.999 sequências de
detalhe; o valor financeiro continua vindo somente de A ou J.

## Evidência e limite operacional

O manual Multipag v6 define as posições do segmento 5 para conta e
títulos e o ACBr `GeraSegmento5` confirma a disposição usada aqui. A
aceitação de lista de débito, documentos e TED judicial continua
dependente de convênio e homologação Bradesco; esta entrega não afirma
liquidação nem altera os leitores de retorno existentes.
