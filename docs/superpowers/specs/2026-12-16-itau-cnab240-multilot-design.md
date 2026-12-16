# CNAB 240 multilote Itaú — Desenho

## Objetivo

Permitir que `ItauPagForGenerator` componha várias `PaymentRemittance`
homogêneas em um único arquivo SISPAG CNAB 240, sem alterar a geração de um
lote.

## Regras confirmadas

- O SISPAG permite diversos lotes de serviço em um arquivo; cada lote contém
  somente um tipo e uma forma de pagamento.
- Os lotes são sequenciais, começando em `0001`.
- O trailer de arquivo conta os lotes (registros tipo `1`) e todos os registros
  físicos de tipos `0`, `1`, `3`, `5` e `9`.
- Lotes Pix precisam ser enviados em arquivo separado das demais formas. Um
  arquivo multilote Itaú pode conter somente lotes Pix ou somente lotes que não
  sejam Pix.

## API Python

```python
ItauPagForGenerator().generate_batches((remittance_a, remittance_b))
```

- Aceita uma tupla não vazia de até 9.998 `PaymentRemittance`.
- Todas compartilham empresa, `sequence`, `generated_at` e `test_mode`.
- Cada remessa é validada pela mesma rota de `generate()` antes da composição.
- A composição é atômica: erro em qualquer lote devolve apenas diagnóstico.
- Uma tupla de um elemento gera bytes idênticos a `generate(remittance)`.

## Fora de escopo

- Homologação do convênio ou aceite de combinações específicas de modalidades.
- Misturar Pix com qualquer outra modalidade no mesmo arquivo.
- Novos segmentos, retorno, baixa automática ou mudança no leiaute unitário.

## Invariantes

- Os detalhes e trailers de cada lote continuam byte a byte os mesmos, exceto
  pela renumeração física do lote.
- O header é único e precisa ser idêntico entre as remessas.
- A reserva de 211 espaços do trailer Itaú permanece intacta.
