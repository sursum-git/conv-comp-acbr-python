# Plano — Pix Santander por dados bancários B05

## Task 1 — Implementação e testes

Arquivos previstos:

- `src/pagfor/santander.py`
- `src/pagfor/_pix.py` (somente se necessário para reutilizar a validação de
  TXID/mensagem sem alterar bytes dos chamadores existentes)
- `tests/test_pagfor_santander.py`

Passos:

1. Criar testes RED posicionais para B05 em conta corrente, com e sem
   mensagem, e regressões byte a byte do Pix por chave.
2. Encapsular a montagem B05 e selecionar o caminho apenas quando
   `pix_key=None`.
3. Validar favorecido/conta/COMPE, tipo de conta, ISPB e TXID antes de montar
   os bytes; preservar atomicidade do lote.
4. Rejeitar de forma explícita poupança, conta de pagamento e rota ISPB até a
   implementação homologada correspondente.
5. Rodar testes Santander e suíte completa com warnings como erro.

Critérios de aceite:

- A/B B05 têm offsets corretos, sequência física e totais corretos.
- O Pix por chave existente não muda seus bytes nem diagnósticos.
- A implementação não apresenta conta de pagamento ou ISPB como suportados.

## Task 2 — Documentação e cobertura

Arquivos previstos:

- `README.md`
- `docs/pagfor-cobertura.md`
- estes documentos de desenho/plano

Registrar que `PixTransferPayment(pix_key=None)` seleciona B05 apenas no
Santander, para conta corrente (`account_type=None` ou `"01"`) e banco COMPE.
Documentar explicitamente a rejeição de poupança (`"03"`), conta de pagamento
(`"02"`, que exige segmento C) e rota somente por ISPB. Informar que a
homologação do convênio para A/B na forma 45 é obrigatória antes de produção e
não amplia a cobertura das variantes excluídas. Referenciar o manual oficial
Santander v11.7, notas G032–G035.
