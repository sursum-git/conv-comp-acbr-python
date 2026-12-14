# Manutenção de tributos veiculares Santander — desenho técnico

## Objetivo

Permitir bloquear e desbloquear agendamentos Santander já devolvidos pelo
banco para IPVA, DPVAT e licenciamento, sem criar um novo leiaute físico.

## Fonte e contrato

O manual Santander YLEC_2403 v11.7 define os três produtos como segmentos N:
N3/IPVA (forma 25), N4/DPVAT (27) e N5/licenciamento (26), no lote
`C/22/<forma>/010`. As notas G011/G012 definem alteração `5` com instrução
`10` (bloqueio) ou `11` (desbloqueio), resultando em `510` e `511` nas
posições 15–17. G017 exige o Nosso Número devolvido pelo banco nas posições
38–57. O trailer continua totalizando o valor original do N.

Fonte: [manual Santander v11.7, segmentos N e instruções](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=26).

## Escopo

- Ampliar `SantanderTaxScheduleInstruction.original_payment` para aceitar
  `IpvaPayment`, `DpvatPayment` e `LicensingPayment`, além de GPS e DARF.
- Reutilizar `_schedule_tax()` após o serializador já existente de cada guia.
- Preservar toda a linha N, exceto movimento (15–17) e Nosso Número (38–57).
- Manter lote exclusivo, forma, versão 010, sequencial e total financeiro da
  guia original.
- Rejeitar mistura de tipos de guia, instruções com inclusões e Nosso Número
  inválido ou repetido, seguindo a política existente.

## Fora de escopo

- Envio, retorno, baixa automática ou homologação bancária.
- Alteração de data, valor, cancelamento ou formas tributárias não documentadas.
- Mudanças em Banco do Brasil, Itaú ou nos serializadores de inclusão.

## Risco conhecido

A estrutura é pública e atual, mas a transmissão exige homologação do
convênio Santander e uso de um Nosso Número efetivamente retornado pelo banco.
