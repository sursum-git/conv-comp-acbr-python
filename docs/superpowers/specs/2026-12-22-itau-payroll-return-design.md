# Retorno de folha Itaú — desenho

## Objetivo

Adicionar `parse_itau_payroll_return(content, production=False)` para ler os
retornos SISPAG de folha Itaú nos lotes `341/C/30/01/040` (conta-corrente) e
`341/C/30/60/040` (Cartão Salário), exclusivamente para conferência.

## Contrato público

O parser devolve `ItauPayrollReturn`, formado por `ItauPayrollReturnBatch` e
pagamentos `ItauAccountReturnPayment`, reaproveitando os campos já públicos
do segmento A e dos complementos B, C e Z. Cada lote expõe `form`,
`trailer_profile` e `total_amount`.

Os segmentos D, E e F não serão interpretados nesta primeira versão. Eles
serão preservados, na ordem recebida, em `payment.raw_complements` como
`ItauReturnRawComplement(sequence, segment, raw_complement)`. Esse campo é
adicionado com valor padrão vazio ao pagamento de conta existente, mantendo a
compatibilidade dos retornos C/20.

`parse_itau_account_return()` continua exclusivo para C/20. O novo parser
rejeita C/20 e qualquer outra combinação fora de C/30/01 ou C/30/60.

## Validação

- Aceitar somente arquivo Itaú de retorno 240 posições, banco `341`, direção
  `2`, versões `080` ou `081`, cabeçalho de arquivo, lotes e trailer coerentes.
- Exigir brancos nas posições 30–240 do trailer de arquivo, conforme o
  layout SISPAG.
- Em cada lote, exigir `C/30`, forma `01` ou `60`, versão `040`, total de
  registros físico e a identidade completa empresa/conta/nome igual ao header
  de arquivo.
- Cada grupo lógico começa em A e aceita B opcional, C repetível, D/E/F
  opcionais e Z opcional, nessa ordem. Segmento fora da ordem, duplicado (fora
  de C) ou sem A é inválido.
- Aceitar exatamente dois perfis de trailer:
  - `sispag_standard_18v2`: total nas posições 24–41, zeros 42–59 e brancos
    60–230, como o layout SISPAG;
  - `acbr_salary_4x14`: total nos primeiros 14 caracteres da posição 24,
    três acumuladores de 14 caracteres zerados e brancos até a posição 230,
    como a remessa salarial atual do ACBr.
- O total do perfil identificado deve ser numérico e igual à soma dos A com
  movimento de inclusão `000`, `001`, `002` ou `003`; inconsistência aborta
  a leitura sem resultado parcial.
- `production` deve ser booleano. Mesmo em `True`, todos os pagamentos ficam
  com `is_settled=False`: não há evidência homologada suficiente para baixar
  folha automaticamente, sobretudo na forma 60.

## Implementação

O módulo novo reutiliza `_read_itau_file`, `_logical_groups`, `_payment`,
`_read_amount` e os dataclasses do retorno C/20. Ele só filtra D/E/F antes de
delegar B/C/Z ao leitor consolidado, preservando-os de modo opaco. Assim, a
semântica já coberta de A/B/C/Z não é duplicada nem o leitor fornecedor é
aberto para folha.

## Evidências

O layout SISPAG descreve o serviço `30`, as formas `01` e `60`, a sequência
A/B/C/D/E/F/Z e o trailer padrão de 18 posições. O leitor e gravador Itaú do
ACBr percorrem D/E/F sem materializá-los e gravam a folha com quatro campos de
14 posições, o perfil legado que precisa permanecer legível.

- [Manual SISPAG CNAB, estrutura A/B/C/D/E/F/Z](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=6)
- [Manual SISPAG CNAB, trailer de lote](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=23)
- [Leitor Itaú do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.LerTxtRetorno.pas)
- [Gravador Itaú do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)
