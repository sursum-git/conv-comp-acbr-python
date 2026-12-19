# Ordem de Pagamento Itaú

## Objetivo

Adicionar a Ordem de Pagamento à disposição do favorecido do SISPAG Itaú. A
saída básica será o lote exclusivo `341/C/20/10/040`, com um segmento A para
cada OP.

## Fonte e limites

O manual SISPAG classifica a forma `10` como Ordem de Pagamento à disposição,
requer o segmento A para OP e admite B/C apenas como complementos opcionais.
O escritor do ACBr segue a mesma regra: preserva a agência de saque e zera
conta/DAC quando a forma é OP. Esta entrega não inventa B/C, D/E/F ou Z na
remessa.

Fontes:

- [Manual SISPAG, estrutura e segmento A](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=15)
- [Manual SISPAG, formas de pagamento e notas](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=50)
- [Escritor Itaú do ACBr](https://svn.code.sf.net/p/acbr/code/trunk2/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)

## API pública

```python
ItauOrderPayment(
    beneficiary=IdentifiedParty("Ana da Silva", "52998224725"),
    withdrawal_branch="1234",
    payment_date=date(2026, 12, 15),
    amount=Decimal("25.13"),
    reference="OP-001",
)
```

O modelo dedicado evita representar uma OP como crédito em uma conta bancária
inexistente. `withdrawal_branch` tem de conter uma agência Itaú diferente de
zero, com quatro dígitos. `beneficiary.tax_id` aceita CPF/CNPJ no formato numérico que o modelo
geral aceita e ocupa A.204--217; o manual exige essa identificação para OP.

## Serialização

| Campo | Conteúdo |
| --- | --- |
| Cabeçalho de lote | `341/C/20/10/040` |
| A.18--20 | `000` |
| A.21--23 | `341` |
| A.24--28 | `0` + agência de saque |
| A.29 | branco |
| A.30--41 | doze zeros |
| A.42--43 | branco + `0` |
| A.44--73 | nome do favorecido |
| A.74--93 | referência da empresa |
| A.94--101 | data de pagamento |
| A.120--134 | valor da OP em centavos |
| A.204--217 | CPF/CNPJ normalizado |

O lote é exclusivo: não mistura OP com crédito, TED, DOC, Pix, boleto ou
tributo. O prazo mínimo operacional indicado pelo banco é um dia útil; a
classe não implementa calendário bancário, portanto a homologação do convênio
continua obrigatória.

## Retorno e manutenção

O leitor já entende os campos genéricos A/B/C/Z. Ele passará a aceitar as formas
`10` e `11` (esta somente de retorno, para OP de acerto), mas nunca marcará uma OP como liquidada automaticamente: as ocorrências
de emissão/expiração de OP não comprovam saque conciliado.

`ItauScheduleInstruction(payment_form="10", ...)` reutilizará o segmento A
para as operações confirmadas pelo manual: `change_amount` (517),
`reschedule` (519) e `cancel` (999), sempre mediante `our_number` retornado
pelo banco.
