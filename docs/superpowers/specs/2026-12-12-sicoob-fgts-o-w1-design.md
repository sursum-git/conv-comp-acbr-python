# FGTS Sicoob O + W1 — desenho

## Objetivo

Adicionar ao PagFor Sicoob (756) a remessa de `FGTSPayment` em pares físicos
O+W1, sem modificar os perfis já entregues para Bradesco e Santander.

## Fonte e perfil

O [Guia Sicoob CNAB 240 v3.3](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=28)
e o escritor ACBr `2784a56` confirmam arquivo `087`, lote
`C/22/11/012`, indicador de débito `01` e um W1 logo após O para FGTS.

Aceitar receitas normalizadas:

- convênio Caixa `0181`: `0418`, `0604`;
- convênio Caixa `0182`: `0327`, `0337`, `0345`.

O convênio de empresa em `Company.agreement_code` é o G007 do Sicoob, não o
convênio Caixa da guia. Não deve ser usado para inferir `0181` ou `0182`.

## Reuso e exceção local

`_fgts_w1_segment(payment, sequence, "756")` já reproduz o W1 herdado do
ACBr e deve ser usado sem alteração: receita em quatro posições mais dois
brancos, CNPJ tipo `01`, CEI tipo `04` e CEI completado à esquerda a 14.

O usa a validação de `_concession_segment`, mas o perfil Sicoob-FGTS deve
substituir estritamente as posições 62–91/G013 por 30 espaços. Essa adaptação
fica local a `sicoob.py`: não alterar o escritor O compartilhado nem o modelo.
`concessionaire_name` do `FGTSPayment` é deliberadamente ignorado neste
perfil. O `our_number` conserva a regra do O Sicoob existente (opcional).

## Regras operacionais

- Lote exclusivo e homogêneo de `FGTSPayment`; até 49.999 guias.
- Sequência física O=1, W1=2, O=3, W1=4.
- Ambos contam nos trailers; somente O soma valor financeiro.
- W1: posições 177–178 `01`, 179–184 receita, 185–186 tipo de documento,
  187–200 inscrição, 201–216 identificador FGTS, 217–225 lacre e 226–227 DV.
- A descrição editorial de 48 caracteres para o bloco 179–228 diverge do
  intervalo posicional e do ACBr (50 bytes). As posições e 240 bytes são a
  fonte de verdade.
- Retorno O/W/Z continua apenas para conferência; não implementar manutenção
  ou baixa automática de FGTS.

## Verificação

Cobrir offsets, receitas permitidas e rejeitadas, CNPJ/CEI, nome O em branco,
sequências, trailers, total único, atomidade, lote misto, limite, exemplo CLI
e regressões de Sicoob/Bradesco/Santander. Homologação do convênio e das
receitas segue obrigatória antes de produção.
