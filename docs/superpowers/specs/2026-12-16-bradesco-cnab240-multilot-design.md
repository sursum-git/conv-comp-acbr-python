# Multilote CNAB 240 Bradesco — Design

## Objetivo

Adicionar `BradescoPagForGenerator.generate_batches(...)` para compor um arquivo Multipag CNAB 240 com até 9.998 lotes Bradesco já válidos, sem alterar o resultado unitário de `generate(...)`.

## Escopo

- A API pública receberá uma tupla de `PaymentRemittance` e os mesmos argumentos opcionais de `generate`: `dda` e `darj_profile`.
- Cada remessa continuará sendo construída pelo caminho unitário existente, inclusive suas validações, trailers, sequenciais e totais.
- O núcleo compartilhado `_require_batch_remittances` validará tipo, quantidade e contexto comum; `_assemble_batches` fará apenas a renumeração de lote e o trailer de arquivo.
- O arquivo final terá o header comum, os corpos de lote renumerados de `0001` a `9998` e trailer Bradesco com reserva `"000000" + " " * 205`.
- Os lotes Pix (formas `45` e `47`) só podem coexistir com outros lotes Pix. Lotes Pix e não Pix terão erro atômico em `remittances`.
- Pix por transferência e QR Pix podem coexistir, pois ambos pertencem ao arquivo Pix. A aceitação comercial dessa combinação continua dependente do convênio Bradesco.
- `darj_profile="acbr_compatibility"` será aplicado a todos os lotes, preservando a regra já existente de exclusividade de DARJ e de DDA desabilitado.

## Decisões

- A validação é atômica: erro em qualquer lote devolve `GenerationResult` sem `content`.
- Um único lote deve produzir os mesmos bytes de `generate(...)` com os mesmos argumentos.
- A numeração e a unicidade de manutenção continuam locais a cada lote, porque cada remessa é construída e validada como lote independente antes da composição.
- Não há mistura implícita de perfis: o único perfil alternativo é o `darj_profile` único aplicado à chamada inteira.

## Fora de escopo

- Homologação bancária, envio ao Bradesco e confirmação de aceite pelo convênio.
- Alterar os leiautes dos lotes unitários ou ampliar modalidades de pagamento.
- Mudar os limites ou o significado dos totais internos de cada lote.

## Verificação

- Testes posicionais compararão o arquivo multilote aos arquivos unitários já validados.
- Testes cobrirão contexto divergente, erro tardio atômico, isolamento Pix, Pix 45+47 e perfil DARJ.
- A regressão Bradesco e a suíte de multilote CNAB 240 serão executadas com `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`.
