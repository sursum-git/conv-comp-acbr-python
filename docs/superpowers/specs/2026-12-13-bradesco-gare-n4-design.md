# GARE-SP N4 Bradesco — desenho

## Objetivo

Adicionar ao PagFor Bradesco (237) a inclusão de `GareSpPayment` em um
registro N4 por guia, sem alterar Banco do Brasil, Itaú, modelos públicos ou
o leitor de retorno já existente.

## Fonte e perfil

O [manual Multipag Bradesco v6](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=38)
define o N4 GARE-SP. O perfil de remessa é arquivo `089`, lote
`C/22/<forma>/012` e indicador de débito `01` nas posições 223–224.

O mapeamento é local e explícito:

| `GareSpPayment.tax_type` | forma no lote | N4.133–134 |
| --- | --- | --- |
| `ICMS` | `22` | `22` |
| `DR` | `23` | `23` |
| `ITCMD` | `24` | `24` |

Cada lote deve conter apenas GAREs da mesma forma. A inclusão usa movimento
`000`, `payer_reference` em N4.18–37 e deixa N4.38–57 (`our_number`) vazio.

## Serialização N4

O detalhe tem 240 bytes e usa:

| Posições | Campo |
| --- | --- |
| 1–17 | `237`, lote `0001`, registro 3, sequencial, `N000` |
| 18–37 / 38–57 | `payer_reference` / 20 espaços |
| 58–87 | `taxpayer_name` |
| 88–95 | `payment_date` em `DDMMAAAA` |
| 96–110 | receita + juros + multa, 15 dígitos em centavos |
| 111–116 | `revenue_code` de quatro dígitos mais dois espaços |
| 117–118 / 119–132 | `01` CNPJ ou `02` CPF / documento completado a 14 |
| 133–134 | forma GARE do mapa acima |
| 135–142 | `due_date` em `DDMMAAAA` |
| 143–154 / 155–167 | `state_registration` / `label_number` |
| 168–173 / 174–186 | `reference` MMAAAA / `installment_number` |
| 187–201 / 202–215 / 216–229 | receita (15), juros (14), multa (14) |
| 230–240 | 11 espaços |

`revenue_amount` é positivo; `interest_amount` e `penalty_amount` aceitam
zero. Receita comporta 13 dígitos inteiros; juros e multa, 12. O total deve
caber em 15 dígitos em centavos. A ordem física é **juros antes de multa**.

## Reuso e limites

Reusar somente os helpers baixos `_record`, `_digits`, `_tax_id`, `_cents`,
`_date_field`, `_text`, `_identifier`, `_finish_transfer_file` e
`valid_numeric_registration`. Criar um serializador N4 local em
`bradesco.py`; não reutilizar o serializador privado do BB nem o do Itaú.

O N4 genérico do ACBr não é a norma: a enumeração não mapeia `22/23/24` e o
writer grava multa antes de juros. O writer Bradesco do ACBr também deixa
lotes somente N4 em versão `040` e sem débito; este perfil corrige ambos
conforme o manual.

Validar CPF/CNPJ inclusive dígito verificador, receita numérica exata de
quatro dígitos diferente de zero, IE com 12 dígitos, etiqueta e parcela com
até 13 dígitos e referência MMAAAA com mês 01–12 e ano diferente de zero.
`receipt_messages` e `our_number` preenchidos são rejeitados. Não há W,
manutenção, cancelamento, reagendamento ou baixa automática N4 neste escopo.

O lote aceita no máximo 99.999 guias e não pode misturar GARE, GPS, DARF,
DARF Simples, O, A, J ou Pix. O parser de retorno N4 existente continua
inalterado.

## Documentação e verificação

Acrescentar `--gare-sp` ao exemplo Bradesco, documentar o lote exclusivo,
formas, restrições e obrigatoriedade de homologação no README e marcar N4
Bradesco como implementado na matriz. Testar offsets das três formas,
sequência/trailers/totais, erros atômicos, misturas nas duas ordens, limite e
CLI. A aceitação em produção depende de homologação do convênio Bradesco.
