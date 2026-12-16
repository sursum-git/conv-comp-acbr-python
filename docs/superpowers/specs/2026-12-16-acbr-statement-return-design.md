# Retorno de extrato CNAB-240 — design

## Objetivo

Converter a leitura ACBr do Segmento E de conciliação bancária em um parser
Python reutilizável e somente leitura. A primeira entrega disponibiliza um
perfil público explícito, sem publicar wrappers que insinuem homologação de
retorno por banco.

## Perfil explícito

A API é `parse_acbr_statement_return(content, profile=...)`. Não há constante
ou wrapper bancário: versões encontradas nos escritores de remessa ACBr não
provam que o banco emita retorno E. O integrador informa banco, versão de
arquivo e versão de lote no `AcbrStatementProfile`; um wrapper por banco só
entra depois de amostra real ou manual de retorno aplicável.

## Estrutura aceita

O arquivo precisa obedecer à máquina de estados:

```text
0 -> (1[E/04/40] -> 3E+ -> 5)+ -> 9
```

O `3E` pertence ao lote, não a um pagamento A. Um lote precisa conter pelo
menos um lançamento E.

O parser valida tamanho de 240 bytes, banco, tipo de retorno, versão do
arquivo, sequencial, número físico do lote/detalhe, identidade de empresa e
conta entre header, cada E e trailer, contagem do trailer de lote em 171–176, totais
de débitos/créditos e contagens do trailer de arquivo, inclusive contas
conciliadas. Ctrl-Z é aceito somente como último byte.

## Dados expostos

Os modelos preservam conta como texto, inclusive zeros à esquerda, e valores
como `Decimal`. O Segmento E expõe natureza, complemento, CPMF, datas,
valor, D/C, categoria, histórico e todas as 39 posições do documento
(202–240). Essas posições não são ocorrências e nunca devem passar pelo
leitor de ocorrências.

O trailer de lote expõe saldo, bloqueios, limite e totais. A área 213–240 do
trailer é preservada como reservada bruta, sem inferir ocorrências de pagamento.

## Limites

- Não há `is_settled`, baixa, matching de pagamentos, envio ao banco ou
  homologação.
- Segmento F, gestão de caixa e o Segmento 5 de pagamentos Bradesco não
  pertencem a este parser.
- Perfis de outros bancos exigem versão/envelope confirmados por uma amostra
  real ou manual aplicável antes de ganharem wrappers públicos.
