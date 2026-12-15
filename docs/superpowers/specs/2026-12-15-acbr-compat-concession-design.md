# Perfis O de compatibilidade ACBr

## Objetivo

Converter o caminho de remessa do segmento O que os escritores Cresol e Safra
herdam do ACBrPagFor, sem apresentá-lo como leiaute bancário homologado.

## Contrato

`CresolPagForGenerator` e `SafraPagForGenerator` manterão o comportamento
padrão. A arrecadação só será habilitada por um perfil explícito, com serviço e
forma informados pelo chamador. Cresol também recebe o indicador de débito
`01`, `02` ou `03`. O lote aceitará exclusivamente
`ConcessionPayment`.

## Reuso

`_SupplierBatch` passará a parametrizar serviço, forma O e exclusividade do
lote. O mesmo serializador de O e os mesmos trailers continuarão sendo usados
nos dois bancos; cada subclasse preserva apenas sua regra local de versão e
indicador de débito.

## Limites

O recorte cobre apenas O simples. W, 5 e Z opcionais do ACBr não possuem
modelo público correspondente e permanecem fora desta entrega. O perfil
garante paridade posicional com a revisão ACBr `2784a56`, não aceitação pelo
banco: produção depende de homologação do convênio.
