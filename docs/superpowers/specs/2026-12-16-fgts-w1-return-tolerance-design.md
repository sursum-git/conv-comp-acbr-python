# Tolerância compartilhada a W1/FGTS malformado — desenho

## Intenção

Evitar que ocorrências inválidas em um complemento W19/01 impeçam a leitura de
todo o retorno de arrecadação do BB, Caixa, Bradesco ou Santander. O retorno
bruto continua disponível e nenhum pagamento com W pode receber baixa
automática.

## Decisão

`_cnab240_fgts.py` receberá um helper interno que percorre registros W,
projeta somente W1/FGTS válidos e captura exclusivamente `ValueError` levantado
por `_read_fgts_w1_return`. BB, Caixa, Bradesco e Santander passam a usá-lo,
eliminando as quatro variações locais de compreensão.

## Contrato preservado

- W19/01 válido continua em `fgts_w1_complements`, na ordem física.
- W19/01 inválido continua no campo bruto já público de cada banco, mas não
  ganha projeção estruturada.
- W de outro subtipo continua sem projeção.
- A presença de qualquer W continua bloqueando `is_settled`.
- Falhas estruturais de arquivo, lote, sequência, cabeçalho ou trailer não são
  capturadas.

## Escopo excluído

Sicoob fica fora desta extração. Seu leitor converte ocorrências de todo W em
`tax_complements` antes da projeção FGTS; reduzir uma ocorrência inválida a uma
tupla vazia perderia a distinção entre dado ausente e inválido. Esse contrato
precisa de desenho próprio e não será alterado implicitamente.
