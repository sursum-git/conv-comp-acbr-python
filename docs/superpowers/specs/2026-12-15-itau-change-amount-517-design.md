# Alteração de valor SISPAG Itaú (`517`) — design

## Objetivo

Permitir alterar o valor de um pagamento Itaú já agendado, identificado pelo
Nosso Número devolvido no retorno, sem alterar os contratos existentes de
exclusão (`999`) e reagendamento de data (`519`).

## Contrato público

`ItauScheduleInstruction` passa a aceitar:

```python
ItauScheduleInstruction(
    payment_form="01",
    our_number="NOSSO-RETORNO",
    action="change_amount",
    new_payment_amount=Decimal("125.50"),
)
```

O campo `new_payment_amount: Decimal | None = None` será acrescentado após
`new_payment_date`, preservando chamadas posicionais existentes. A ação
aceita será `change_amount`, que grava o movimento `517`; o código bancário
cru `"517"` não será uma API pública.

- `change_amount` exige `new_payment_amount` positivo, finito, em centavos
  inteiros e sem `new_payment_date`;
- `reschedule` exige somente `new_payment_date` e rejeita
  `new_payment_amount`;
- `cancel` rejeita os dois campos de alteração;
- o Nosso Número continua obrigatório, com até 15 posições, e deve conter ao
  menos um caractere diferente de espaço e zero;
- a validação continua atômica: qualquer instrução inválida devolve
  `GenerationResult.content is None` e o diagnóstico aponta o campo e a
  referência da instrução inválida.

## Leiaute

Para `517`, o detalhe contém apenas o prefixo CNAB, movimento, novo valor e
Nosso Número. Todos os outros campos mantêm o preenchimento por picture que
já existe para `519` e `999`: numéricos zerados e alfanuméricos em branco.

| Formas | Segmento | Novo valor (1-based, inclusivo) | Largura |
| --- | --- | --- | --- |
| `01`, `03`, `41`, `45` | A | 120–134 | 15 |
| `30`, `31`, `47` | J | 153–167 | 15 |
| `13`, `19` | O | 122–136 | 15 |
| `17` GPS | N | 86–99 | 14 |
| `16` DARF, `18` DARF Simples | N | 106–119 | 14 |
| `22` GARE-SP ICMS | N | 125–138 | 14 |
| `25` IPVA, `27` DPVAT | N | 95–108 | 14 |
| `35` FGTS | N | 152–165 | 14 |

O Nosso Número segue em A.135–149 e em J/N/O.216–230. DARJ (`21`) e
licenciamento (`26`) permanecem fora da manutenção porque o leiaute atual do
SISPAG não confirma seus campos de alteração.

O total financeiro do trailer fica zerado para `517`, como já ocorre em
`519` e `999`; a contagem física de registros continua normal. A nota 17 do
SISPAG limita a soma aos movimentos de inclusão `000`, `001`, `002` e `003`.

## Compatibilidade e limites

As saídas de `cancel` e `reschedule` devem permanecer byte a byte
compatíveis. A implementação abrange todas as formas atualmente aceitas pela
manutenção Itaú, inclusive `45` e `47`, mas a aceitação de manutenção Pix
depende de homologação do convênio. Não serão incluídos retorno, baixa
automática, DARJ, licenciamento, nem mudanças em outros bancos.

## Evidências

- [SISPAG v086 — Nota 10, movimento 517](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=57)
- [SISPAG v086 — Nota 17, totais](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=63)
- [SISPAG v086 — Anexo C, tributos](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=85)
- [Escritor Itaú no ACBr analisado](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)
