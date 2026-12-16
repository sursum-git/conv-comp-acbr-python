# Crédito em conta-poupança (forma 05) — design

## Objetivo

Permitir que Bradesco, Caixa e Santander emitam crédito interno em conta
poupança na forma CNAB 240 `05`, preservando byte a byte a saída atual para
contas correntes.

## Decisão

`BankAccount.account_type="03"` seleciona poupança somente para
`AccountPayment` cujo favorecido pertença ao mesmo banco de origem. A rota
exige câmara `000`, sem `transfer_method`, `transfer_code` ou `ispb`.
`None` e `"01"` mantêm a forma `01`.

Cada adaptador seleciona a forma localmente; `_transfer()` compartilhado não
será alterado. A Caixa grava `2` em A.18. Bradesco e Santander usam A/B
convencionais sem marcar `PP`.

## Limites

- Lotes `01` e `05` não podem ser misturados.
- TED, DOC, destino externo, agendamento, bloqueio, desbloqueio,
  cancelamento, Segmento 5 e retenção Bradesco não são habilitados para forma `05`.
- Não há promessa de aceite: a habilitação e a homologação do convênio são
  responsabilidade do integrador.

## Evidências

- O ACBr converte `flCreditoContaPoupanca` em `05`.
- Bradesco: G029 `05`, manual Multipag, página 83.
- Caixa: G029 `05` e A.18=`2`, MO37270, páginas 41 e 17.
- Santander: G002 `05`, leiaute de fornecedores v11.7, página 39.

