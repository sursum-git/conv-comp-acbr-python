# Integridade do código de barras FGTS

## Intenção

Eliminar a aceitação permissiva de códigos de arrecadação em remessas
`FGTSPayment` de Bradesco, Santander e Sicoob. Hoje esses três perfis validam
apenas os 44 dígitos e o prefixo `8`, o que permite que um código de
telecomunicação ou um código sem DAC seja enviado como FGTS.

## Desenho escolhido

Será criado um validador interno em `_cnab240_fgts.py`, reutilizado pelos três
geradores antes de montar o `ConcessionPayment` e o par O/W1. Ele não altera a
validação genérica de `ConcessionPayment`, pois esta continua atendendo outros
tipos de arrecadação.

O validador receberá a guia e o convênio esperado, retornará o código óptico
validado e rejeitará com `_InvalidField("barcode", ...)` quando qualquer regra
falhar. Ele preservará a prioridade já usada pela Caixa: validar
`payment_amount` antes do código de barras.

## Regras confirmadas

- O código óptico tem exatamente 44 dígitos e começa por `85`: arrecadação,
  segmento FGTS `5`.
- O identificador de valor é `6` ou `8`, o DAC geral é válido e os 11 dígitos
  de valor (posições 5--15, em base 1) equivalem exatamente a
  `payment_amount` em centavos. Será reutilizado `_payment_value_matches(...,
  exceptional_mod11_digit=0)`.
- O convênio ocupa as posições 16--19 (base 1): receitas `0418` e `0604`
  exigem `0181`; receitas `0327`, `0337` e `0345` exigem `0182`.
- Bradesco e Sicoob suportam os cinco códigos de receita já aceitos por seus
  adaptadores. Santander continua restrito a `0418` e `0604`, portanto usa
  somente `0181`.
- A normalização atual de receitas curtas (`418`, `604`, `327`, `337`, `345`)
  continua inalterada.

Essas regras são compatíveis com a validação existente do FGTS Caixa e com os
manuais de Bradesco Multipag, Santander e Sicoob. A alteração não promete
homologação bancária, não altera retorno, baixa, manutenção, modelos públicos
ou outros bancos.

## Fora de escopo

- Reescrever a validação da Caixa ou do Banco do Brasil.
- Validar qualquer `ConcessionPayment` genérico como se fosse FGTS.
- Interpretar dados internos do campo livre além do convênio necessário.
- Alterar leiaute CNAB, O/W1, totais, sequenciamento ou critérios de baixa.

## Critérios de aceitação

1. Os três geradores aceitam códigos FGTS válidos com indicador monetário `6`
   ou `8`, DAC e valor corretos.
2. Bradesco e Sicoob aceitam ambos os pares receita/convênio documentados;
   Santander aceita apenas `0418|0604` com `0181`.
3. Segmento diferente de `5`, indicador inválido, DAC alterado, valor
   divergente ou par receita/convênio incorreto produz diagnóstico `barcode`,
   conserva `payer_reference` e não gera conteúdo parcial.
4. Testes posicionais existentes continuam verificando O/W1, trailers e
   totais, agora com códigos ópticos válidos.
5. Documentação pública descreve a validação mais restrita e mantém a ressalva
   de homologação.
