# Sicoob PagFor — Pix por QR Code

## Intenção

Permitir remessa Sicoob de cobrança Pix por QR Code no serviço `20`, forma `47`, sem duplicar o serializador CNAB 240 de J/J52-Pix já compartilhado pelo projeto.

## Contexto e decisão

O usuário delegou a escolha de implementação e pediu continuidade autônoma. O guia PagFor Sicoob v4 define a forma `47` com um J e um J52-Pix obrigatório, em que chave ou URL ocupa 79 posições e TXID 30. O adaptador atual chama apenas o escritor convencional e rejeita os dois campos.

## Objetivos

- Aceitar `BoletoPayment` QR com `pix_key` e `pix_txid` obrigatórios.
- Gerar lote `C/20/47/040`, um J e exclusivamente um J52-Pix de 240 posições por cobrança.
- Reutilizar `_boleto_segments` e as validações compartilhadas de chave/TXID; não alterar o modelo público.
- Exigir código de barras real, numérico e com 44 posições fornecido pela integração; não inventar sentinela para QR.
- Manter formas convencionais `30` e `31` sem alteração.

## Fora de escopo

- Retorno ou baixa automática da forma `47`.
- QR Pix sem TXID, J52 convencional adicional, sacador/avalista no QR e lote misto de QR com boleto convencional.
- Inferir URL, chave, valor, data ou código de barras a partir de dados externos.

## Abordagens consideradas

1. **Reutilizar `_boleto_segments` com configuração QR — escolhida.** Já produz J52-Pix com os limites corretos e permite selecionar somente esse complemento.
2. Criar um serializador Sicoob duplicado. Rejeitada: aumentaria risco de divergência posicional sem necessidade.
3. Preservar a rejeição atual. Rejeitada: o guia atual documenta forma `47` e os dados necessários já existem no modelo.

## Contrato

- A presença de `pix_key` ou `pix_txid` seleciona QR; ambos devem ser ASCII imprimíveis e ter, respectivamente, até 79 e 30 posições.
- QR exige código de barras numérico de 44 posições e valores nominal e de pagamento positivos, lote exclusivo e `sacador_avalista=None`.
- O J52-Pix é único: chave/URL em 132–210, TXID em 211–240 e movimento `01`. Não há J52 convencional.
- O detalhe J preserva as validações financeiras compartilhadas. O valor do pagamento deve corresponder ao nominal menos o desconto mais o acréscimo, tanto para chave estática quanto para URL dinâmica.
- A posição 223–230 do cabeçalho do lote da forma `47` fica em branco. A homologação Sicoob continua necessária para confirmar o convênio QR.

## Critérios de aceite

- Testes RED e GREEN cobrem QR estático e URL dinâmica sem protocolo, posições J/J52-Pix, sequenciais, trailers e totalização.
- Testes rejeitam chave ou TXID ausente/inválido (inclusive `***`), barcode ausente/inválido, valores não positivos ou divergentes, sacador/avalista e mistura com forma `30/31`, sem arquivo parcial.
- Boleto convencional continua com J/J52 convencional e os testes existentes permanecem verdes.
