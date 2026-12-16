# Retorno Sicoob com W inválido — desenho

## Intenção

Um complemento `W` com campo de ocorrência inválido não pode interromper a
leitura de pagamentos posteriores no retorno Sicoob `087/012`. A biblioteca
precisa conservar a evidência recebida e distinguir uma ocorrência ausente de
uma ocorrência inválida, sem dar baixa automática.

## Escopo

- Ler `O/W*/Z` mesmo quando um `W` contém ocorrência não alfanumérica.
- Preservar o corpo e as dez posições brutas de ocorrência do `W`.
- Expor `occurrences_valid=False` para um `W` cuja interpretação falhou.
- Reutilizar a projeção comum de W1/FGTS, que ignora somente o erro de leitura
  estruturada de W1.
- Manter `is_settled=False` quando houver qualquer `W`.

Não altera remessa, baixa automática, estrutura física do CNAB ou outros
bancos.

## Decisão

`SicoobConcessionReturnComplement` ganha os campos keyword-only
`raw_occurrences` e `occurrences_valid`. Um helper local cria o complemento:
converte sequência e corpo normalmente, tenta apenas `_occurrences(detail)` e,
se esse passo levantar `ValueError`, mantém `occurrences=()`, as dez posições
brutas e `occurrences_valid=False`. Erros de sequência, largura, cabeçalho,
trailer ou agrupamento continuam sendo propagados.

O leitor de FGTS passa a usar `_read_fgts_w1_complements`, já compartilhado
pelos demais bancos. Assim, um W1 inválido permanece na evidência de tributos,
não recebe projeção FGTS e não impede o próximo pagamento.

## Alternativas consideradas

1. Substituir silenciosamente a ocorrência inválida por `()`: rejeitada, pois
   confunde dado vazio com dado inválido.
2. Recusar todo o retorno: é o comportamento atual e descarta pagamentos
   posteriores válidos.
3. Acrescentar uma marca explícita e conservar o texto: escolhida, pois é
   auditável, retrocompatível para construtores posicionais e conservadora para
   conciliação.

## Verificação

- W1 inválido seguido de um pagamento com W1 válido lê os dois grupos, guarda o
  primeiro como inválido e mantém o segundo estruturado.
- W não-W1 inválido também fica disponível com a marca explícita.
- Os testes existentes de estrutura inválida continuam levantando `ValueError`.
