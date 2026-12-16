# Exclusão de agendamento em conta do Banco do Brasil — desenho

## Intenção

Permitir que o PagFor do Banco do Brasil gere a exclusão de um pagamento em
conta já agendado, reproduzindo a serialização do segmento A do ACBr sem
apresentar a operação como homologada pelo convênio.

## Decisão

Será criado `BBAccountScheduleCancellation`, um invólucro explícito para um
`AccountPayment` original. O gerador BB aceitará um lote exclusivo desse tipo
e gravará o segmento A com movimento `999`; todos os demais campos do A e um
eventual B convencional/ISPB virão sem alteração do pagamento original. O
Nosso Número continua em branco, como já ocorre no segmento A Python.

`cancel_scheduled=True` continuará rejeitando `AccountPayment` simples. Isso
evita transformar um sinal global já usado por J, N e O em uma exclusão de
fornecedor sem que o integrador escolha conscientemente a rota de
compatibilidade ACBr.

## Alternativas consideradas

1. Liberar `cancel_scheduled=True` para qualquer `AccountPayment`: menor
   alteração, mas habilitaria um comando ainda não homologado de forma
   silenciosa.
2. Acrescentar campos de cancelamento a `AccountPayment`: poluiria o modelo
   base com uma regra específica do BB e misturaria inclusão e manutenção.
3. Usar um invólucro próprio do BB: escolhido porque torna a intenção visível,
   mantém o modelo reutilizável e preserva o leiaute ACBr conhecido.

## Contrato

```python
BBAccountScheduleCancellation(original_payment: AccountPayment)
```

O lote deve conter somente cancelamentos BB. A operação conserva data,
valor, referência, conta de destino, câmara, finalidade e segmentos B
existentes; altera apenas o movimento do A para `999`. Pix por chave não é
aceito porque não é `AccountPayment` e continua fora desta rota.

## Limites

- Não cria uma chave nova de cancelamento nem infere um convênio bancário.
- Não altera o parser de retorno nem habilita baixa automática.
- Não afirma que o BB aceitará o arquivo: produção exige homologação com
  remessa original e retorno `BF` do próprio convênio.

## Evidência

O escritor `GeraSegmentoA` da revisão ACBr `2784a56` grava
`TipoMovimento`/`CodMovimento` nas posições 15–17 e preserva os demais campos
do crédito, inclusive os segmentos opcionais B e C. O adaptador Python já
emprega `999` para exclusões J, N e O e já mantém o Nosso Número do A em
branco.
