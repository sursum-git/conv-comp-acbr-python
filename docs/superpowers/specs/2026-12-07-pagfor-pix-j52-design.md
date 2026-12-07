# PagFor Banco do Brasil — PIX em Boleto/J52

## Intenção

Permitir que um boleto externo seja pago por PIX no CNAB 240 Banco do Brasil, usando o Segmento J52 em modo PIX.

## Objetivos

- Adicionar dados PIX opcionais ao `BoletoPayment`: chave e TXID.
- Quando ambos forem informados, gerar J52 com chave PIX de até 79 posições e TXID de até 30, no lugar dos campos convencionais de sacador/avalista.
- Preservar lote de boleto externo: serviço 98, forma 31, registros 0/1/J/J52/5/9 e totais atuais.
- Validar ASCII, presença conjunta de chave/TXID e seus tamanhos, retornando diagnósticos sem conteúdo parcial.

## Não objetivos

- Não gerar QR dinâmico, payload EMV, API PIX, consulta, retorno ou conciliação.
- Não implementar PIX de transferência pelo Segmento A nem PIX sem boleto.
- Não misturar J52 convencional e J52 PIX no mesmo boleto.

## Abordagens consideradas

1. Modelo PIX separado: duplicaria dados e serialização de boleto.
2. Campos PIX opcionais no boleto: escolhida; mantém o mesmo J/J52 e seleciona o conteúdo do J52 por dados explícitos.
3. QR/API bancária: fora do escopo por exigir conectividade e credenciais.

## Arquitetura

`BoletoPayment` receberá `pix_key: str | None` e `pix_txid: str | None`. Sem ambos, o J52 convencional existente será mantido. Com ambos, o gerador omitirá campos convencionais finais do J52 e preencherá chave/TXID conforme o layout ACBr/BB. Um campo sem o outro será erro.

## Critérios de aceite

- Boleto PIX gera seis linhas de 240 posições; J52 contém chave e TXID nas posições PIX.
- Boleto sem PIX continua idêntico ao comportamento atual.
- Chave/TXID isolados, não ASCII ou acima dos limites retornam diagnóstico e `content=None`.
- Testes cobrem PIX válido, fallback convencional e erros sem rede.
