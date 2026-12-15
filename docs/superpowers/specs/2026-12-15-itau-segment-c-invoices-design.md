# Segmento C de faturas SISPAG Itaú — design

## Intenção

Permitir que uma remessa de crédito em conta do Itaú descreva as faturas,
retenções, descontos e acréscimos que acompanham um pagamento A/B. O objetivo
é reproduzir o comportamento do escritor ACBr para o segmento C, sem fazer o
chamador montar registros CNAB manualmente.

## Escopo

O recurso é exclusivo do gerador SISPAG Itaú. Ele acrescenta os modelos
imutáveis `ItauInvoice` e `ItauInvoicePayment`, o escritor do segmento C e um
exemplo/documentação. O leitor de retorno já interpreta C e não será mudado.

Não fazem parte deste trabalho: inferir ou conciliar os valores das faturas,
alterar outros bancos, criar um escritor C genérico ou declarar a
homologação bancária como concluída.

## Abordagens consideradas

1. Acrescentar `invoices` a `AccountPayment`. Isso permitiria uma API curta,
   mas adaptadores que aceitam esse modelo por `isinstance` poderiam ignorar
   C silenciosamente. Foi descartado.
2. Criar um segmento C único para todos os bancos. O Itaú ocupa as posições
   15–230 com valores e referência próprios, enquanto Santander, Banrisul e
   Sicredi usam outro leiaute. Foi descartado até haver evidência por banco.
3. Usar um invólucro específico do Itaú sobre `AccountPayment`. É a escolha:
   deixa a intenção explícita, impede descarte silencioso nos demais
   adaptadores e permite reaproveitar A/B, totais e validações existentes.

## Contrato público

`ItauInvoice` representa uma fatura do segmento C:

```python
ItauInvoice(
    reference="FAT-2026-42",
    due_date=date(2026, 12, 20),
    nominal_amount=Decimal("100.00"),
    csll=Decimal("1.00"),
    pis=Decimal("0.65"),
    income_tax=Decimal("1.50"),
    iss=Decimal("0"),
    cofins=Decimal("3.00"),
    discount=Decimal("0"),
    abatement=Decimal("0"),
    other_deductions=Decimal("0"),
    interest=Decimal("0"),
    fine=Decimal("0"),
    other_additions=Decimal("0"),
)
```

`ItauInvoicePayment(payment, invoices)` liga uma tupla não vazia dessas
faturas a exatamente um `AccountPayment`. A referência do pagamento A continua
sendo a referência de diagnóstico e a que entra no segmento A. É permitido
misturar `AccountPayment` simples e `ItauInvoicePayment` no mesmo lote, desde
que todos continuem na mesma modalidade Itaú (`01`, `03` ou `41`). Pix,
boletos, tributos e outros bancos não aceitam o invólucro.

`reference` deve ser ASCII imprimível, não vazia e ter no máximo 20 posições;
`due_date` deve ser `date`; `nominal_amount` é `Decimal` positivo, finito e
expresso em centavos; todas as demais parcelas são `Decimal` finitos, não
negativos, em centavos, e podem ser zero. Cada valor suporta até 13 algarismos
inteiros. Não haverá regra que force a soma das faturas a coincidir com
`AccountPayment.amount`: o ACBr apenas serializa os campos recebidos e o valor
financeiro da remessa continua sendo o do A.

## Leiaute e comportamento

Para cada `ItauInvoicePayment`, a ordem física é A, B e um C para cada fatura.
Os três tipos repetem o mesmo sequencial lógico de cinco posições do
pagamento. Cada C terá 240 posições:

| Posições | Campo |
| --- | --- |
| 1–14 | `34100013` + sequencial lógico + `C` |
| 15–29 | CSLL |
| 30–37 | oito espaços |
| 38–45 | vencimento `DDMMAAAA` |
| 46–60 | valor nominal do documento |
| 61–105 | PIS, IR e ISS |
| 106–120 | COFINS |
| 121–195 | desconto, abatimento, outras deduções, juros e multa |
| 196–210 | outros acréscimos |
| 211–230 | referência da fatura |
| 231–240 | dez espaços |

O total financeiro do trailer soma somente os A. A contagem física inclui
A, B e todos os C. Antes da serialização, o gerador recusará lote acima de
999.995 detalhes, limite imposto pelos campos de seis posições dos trailers.

## Compatibilidade e evidências

As saídas existentes de `AccountPayment` e Pix devem permanecer byte a byte
iguais. A camada de retorno `ItauReturnInvoice` já usa os mesmos campos e
offsets, mas não é reutilizada como entrada porque seus dados são opcionais e
descrevem o retorno, não a remessa.

O desenho segue `TArquivoW_Itau.GeraSegmentoC` do ACBr na revisão
`2784a56ad10f60b9fa412c8d172e495e9d93a0e7`, que é chamado depois de A/B e
mantém a sequência lógica do pagamento. A transmissão exige homologação do
convênio Itaú antes de produção.

Fonte: [escritor Itaú do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas).
