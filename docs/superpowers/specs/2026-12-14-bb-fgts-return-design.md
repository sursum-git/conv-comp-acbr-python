# Retorno de arrecadação/FGTS BB O/W/Z — desenho

## Objetivo

Completar a leitura do retorno de arrecadação do Banco do Brasil para aceitar
um pagamento físico formado por `O`, zero ou mais complementos `W` e um `Z`
opcional. Isso inclui a devolução de guias FGTS remetidas como `O + W1`.

## Escopo

- Aceitar grupos físicos `O`, `O/Z`, `O/W*` e `O/W*/Z` no lote `C/98/11/003`.
- Preservar cada linha `W` integral, já decodificada, em
  `raw_w_complements`.
- Associar o `Z` somente ao `O` que abriu o grupo.
- Manter a leitura atual de campos de `O` e a autenticação de `Z`.
- Impedir `is_settled=True` quando houver qualquer complemento `W`.
- Rejeitar `W` sem `O`, `W` após `Z`, `Z` duplicado e sequenciais físicos
  inválidos.

## Fora do escopo

- Interpretar semanticamente W1, suas receitas ou dados de FGTS.
- Dar baixa automática de FGTS ou de qualquer grupo que contenha `W`.
- Alterar a geração já publicada de remessa O/W1, manutenção ou a API pública
  do parser.

## Decisão

O parser reutilizará `_physical_groups(..., "OWZ", repeatable=("W",))`, o
validador comum de ordem e sequenciamento físico. O campo
`raw_w_complements` será acrescentado ao fim da dataclass, com padrão vazio,
para manter compatibilidade com construções existentes.

Mesmo se O e Z indicarem confirmação, a presença de W torna a liquidação
manual. O manual BB e a FEBRABAN preveem W/W1 no retorno, mas sem uma amostra
homologada que permita correlacionar a guia FGTS devolvida com a remessa,
interpretar ou liquidar automaticamente seria arriscado.

## Evidências e precedentes

- O leitor BB atual já aceita O e Z opcional no mesmo perfil `C/98/11/003`.
- O escritor BB publicado gera FGTS como O/W1 no mesmo perfil.
- O manual BB prevê W/W1 no retorno e Z opcional, quando o comprovante é
  contratado.
- O agrupador comum já é usado para O/W/Z por Santander, Caixa, Sicoob e
  Banrisul, com validação de ordem física.
- O manual do BB documenta o segmento O/W1 de FGTS; a homologação do retorno
  de convênio permanece necessária antes de qualquer baixa automática.

## Alternativas recusadas

1. Tratar W1 como autenticação ou confirmação: W não tem evidência suficiente
   para isso no retorno BB.
2. Criar uma estrutura semântica de FGTS agora: prende a API a offsets não
   homologados. A linha bruta permite evoluir sem perda de informação.
3. Aceitar W e manter a baixa atual: poderia marcar uma guia FGTS como
   liquidada sem comprovação do significado do complemento.
