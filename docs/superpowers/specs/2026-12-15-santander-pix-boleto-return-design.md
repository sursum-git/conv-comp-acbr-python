# Retorno de boleto Pix QR Santander — desenho

## Objetivo

Ler a forma `47` de Pix QR do retorno Santander `033/060`, lote `C/20`, no
mesmo contrato público de `parse_santander_boleto_return()`. A leitura é para
conferência: um registro Pix nunca autoriza baixa automática até existir
arquivo homologado pelo convênio.

## Contrato público

- Criar `SantanderBoletoReturnPixJ52` com `sequence`, `payer`,
  `beneficiary`, `pix_key` e `raw_reserved`.
- `SantanderBoletoReturnPayment.j52` passa a aceitar `None`; a forma
  convencional mantém o J52 atual. Ao final do dataclass, acrescentar
  `pix_txid: str | None = None` e
  `pix_j52: SantanderBoletoReturnPixJ52 | None = None`, preservando os
  argumentos existentes.
- Na forma `47`, `barcode` é `""`, pois as posições 18–61 do J são TXID e não
  código de barras. O TXID é exposto em `pix_txid`, sem padding à direita.
- O J52 Pix devolve pagador em 20–75, recebedor em 76–131, URL/chave em
  132–210, removendo apenas padding final, e preserva 211–240 exatamente em
  `raw_reserved`.

## Estrutura e segurança

- Aceitar somente `033/060/C/20/47`. J seguido de J52 Pix é obrigatório; Z é
  opcional. B e J53 são inválidos para a forma 47. A sequência física, a
  contagem e os totais usam os controles já compartilhados.
- O manual v11.7 traz `031` no cabeçalho Pix, mas a nota G031 informa `030`
  para segmentos diferentes de A. Aceitar exclusivamente `030` e `031` na
  forma 47, documentando a ambiguidade e mantendo `030` para 30/31.
- `is_settled` é sempre `False` na forma 47, inclusive em produção, ocorrência
  `00`, Z válido e totais coerentes. O dado é suficiente para conciliação
  humana, mas não vincula de modo idempotente uma baixa no ERP.
- As chaves de deduplicação convencionais que dependem de código de barras ou
  J52 tradicional não devem rebaixar nem invalidar itens Pix; a proteção
  convencional permanece igual.

## Evidência e homologação pendente

O manual oficial Santander YLEC_2403 v11.7 descreve J, J52 Pix e Z nas
páginas 17–18, a forma `47` e a proibição de B em G002, e o TXID devolvido no
arquivo de movimentação em G036. [Manual oficial](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=17).

Antes de habilitar baixa automática, homologar retorno de crítica,
agendamento, liquidação, reprocessamento e retorno sem Z, incluindo ambos os
números de versão efetivamente aceitos pelo convênio.
