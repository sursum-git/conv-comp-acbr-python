# Segmento J53 DDA compartilhado — Design

## Objetivo

Levar para os adaptadores Python o segmento CNAB 240 J53 de vínculo DDA que
o escritor-base do ACBr emite após o J/J52. O recurso deve cobrir Bradesco,
Cresol, Inter, Safra, Sicoob, Sicredi e Unicred Cooperativa, além de passar a
reutilizar a mesma serialização já disponível para CECRED/Ailos.

## Contrato público

Os geradores Bradesco, Cresol, Inter, Safra, Sicoob, Sicredi e Unicred
Cooperativa passam a aceitar o argumento opcional dda: bool = False em
generate. A API existente da CECRED/Ailos permanece igual.

BoletoPayment.dda_linked=True solicita J53 apenas para aquele título.
dda=True solicita J53 para todos os boletos convencionais de um lote
homogêneo. Ambos os valores são booleanos estritos; 0, 1, texto e None devem
retornar o diagnóstico invalid_field em vez de serem convertidos.

## Leiaute e associação

Para cada título elegível, o J53 é o próximo detalhe físico, imediatamente
após os seus registros J/J52. Ele tem banco do lote, lote 0001, registro 3,
sequência física contínua, segmento J, movimento 00, código 53, pagador final
igual à empresa da remessa e agregador igual a payment.payer. Os dois
participantes ocupam 56 posições cada, seguidos por 109 espaços; a linha
totaliza exatamente 240 posições.

Os títulos continuam contribuindo uma única vez para o valor do lote. O J53
conta somente como detalhe físico: sequências, totalizadores de lote e
totalizador de arquivo devem refletir sua inclusão.

## Elegibilidade e rejeições

J53 só é permitido para boleto convencional com J/J52. Não pode ser emitido
para QR Pix (qualquer pix_key ou pix_txid), pagamentos em conta, arrecadação,
tributos, manutenção/agendamento Bradesco ou outras modalidades. O pedido
global dda=True exige que o primeiro pagamento seja boleto; lotes mistos
continuam retornando o diagnóstico de separação já definido pelo adaptador.

Para um lote homogêneo de boletos, o total físico é 2 * títulos + J53s e nunca
pode ultrapassar 99.999. A rejeição ocorre antes de gravar o primeiro
registro. Limites menores específicos de banco, como os 10.000 títulos do
Sicredi, permanecem válidos.

## Reuso interno

_cnab240_boleto.py concentrará a validação do vínculo, o pré-cálculo de
detalhes J53 e a construção do registro. Os batches compartilhados
_SupplierBatch e _TransferBatch042 devem chamá-lo sem alterar callbacks de
boleto já existentes. Ailos, Bradesco e Sicoob também devem chamar o mesmo
construtor, sem copiar o leiaute de 240 posições.

## Compatibilidade e validação externa

Quando dda=False e nenhum título tem dda_linked=True, a saída atual deve
permanecer byte a byte igual. O formato foi conferido contra o escritor-base
do ACBr na revisão 2784a56; aceitação em produção continua condicionada à
habilitação do serviço e à homologação de cada convênio bancário.

