# Arrecadação O de compatibilidade ACBr para Unicred

## Objetivo

Expor na Unicred Cooperativa o segmento O simples herdado do CNAB 240 do
ACBr, sem alterar o perfil padrão de fornecedores nem o contrato específico
Unimed Lavras.

## Contrato público

`UnicredCooperativaPagForGenerator.generate()` mantém o modo atual por
padrão. O chamador habilita o novo caminho com
`concession_profile="acbr_compatibility"`, `concession_service` e
`concession_form`. O perfil aceita os códigos enumerados pelo ACBr, somente
`ConcessionPayment`, e rejeita DDA e indicador de débito.

O perfil `unimed_lavras_2023` continua limitado aos serviços `20` e `22`,
forma `11`, lote `046`, indicador `01` e Nosso Número vazio. As novas opções
de forma e indicador são rejeitadas nesse perfil, em vez de serem ignoradas.

## Leiaute

O perfil de compatibilidade gera arquivo `136/103`, lote
`C/<serviço>/<forma>/042`, P014 em branco e O `000`. Cada conta contém os
44 dígitos de barras, concessionária, datas, valor, Seu Número e Nosso Número.
O lote suporta até 99.999 itens e não inclui W, 5, Z, movimento/instrução
variável, retorno ou homologação bancária.

## Reuso e limites

O adaptador reutiliza `_resolve_acbr_concession_compatibility`,
`_concession_segment` e `_TransferBatch042`. A serialização O é comum entre o
novo perfil e o Unimed, cuja única regra adicional é exigir Nosso Número
vazio. A separação dos envelopes preserva `042`/brancos para a paridade ACBr e
`046/01` para o contrato Unimed. O aceite da Unicred continua dependente de
convênio e homologação.
