# Arrecadação O de compatibilidade ACBr para CECRED

## Objetivo

Expor no CECRED/Ailos o segmento O simples que o escritor Delphi herda do
CNAB 240, mantendo o comportamento já publicado de A/B, J/J52 e J53.

## Contrato público

`CecredPagForGenerator.generate()` continuará usando o modo existente por
padrão. O chamador habilita o novo caminho somente com
`concession_profile="acbr_compatibility"`, `concession_service` e
`concession_form`. O perfil recebe os códigos enumerados pelo ACBr, aceita
somente `ConcessionPayment` e rejeita DDA e indicador de débito.

## Leiaute

O arquivo é `085/088`; o lote preserva `C/<serviço>/<forma>/045`, P014 em
branco e o cabeçalho CECRED atual. Cada conta produz O `000` com o
serializador compartilhado: barras 44, concessionária 30, vencimento,
pagamento, valor, Seu Número e Nosso Número. Os trailers seguem o helper
compartilhado.

## Reuso e limites

Será extraída a validação comum do perfil ACBr já usada por Cresol e Safra.
O CECRED reutiliza essa validação, `_concession_segment` e
`_finish_transfer_file`, mas mantém a montagem própria de header/lote para
não alterar seus A/B/J atuais. O recorte fixa operação C e O `000`; não
inclui W, 5, Z, movimento/instrução variável, retorno nem homologação do
banco.
