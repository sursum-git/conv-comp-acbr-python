# PagFor — ciclo de Ordem de Pagamento Sicredi

## Intenção

Completar a Ordem de Pagamento (OP) atual do Sicredi, forma `10`, com
cancelamento de inclusão e leitura do retorno A/B/Z no perfil
`748/089/C/20/10/045`.

## Escopo

- Manter a API atual `SicrediPagForGenerator.generate_cancellation()` e
  aceitar como origem uma inclusão OP válida gerada por
  `account_layout="current_089_045"`.
- Reemitir somente as OPs selecionadas, com movimento `999`, sequenciais,
  total, NSA e data/hora recalculados pelo cancelador já compartilhado.
- Estender `parse_sicredi_account_return()` para o lote `C/20/10/045`, em
  grupos físicos `A -> B -> Z`, usando o mesmo objeto de retorno de conta.
- Para OP, validar câmara `000`, banco destinatário numérico, referência,
  A/B/Z e os controles físicos já exigidos para as formas `01` e `41`.
- Permitir `is_settled=True` somente com `production=True` e todos os
  controles estruturais, valores, datas, ocorrências e autenticação já
  exigidos pelo parser de conta Sicredi.

## Fora de escopo

- Manutenção, reagendamento ou alteração de valor de OP.
- Layout legado `082/042`, arquivos multilote e qualquer perfil Pix.
- Declaração de aceite produtivo sem retorno real homologado.

## Fonte e decisões

O manual PagFor do Sicredi lista OP como serviço `20`, forma `10`, com A/B
na remessa e A/B/Z no retorno. Ele define `000` como a câmara de OP, `9/99`
como exclusão e limita OP a R$ 10 mil por item. A inclusão Python já segue
esse perfil e aceita um banco destinatário numérico identificável; o parser
preserva essa regra, em vez de forçar banco `748`.

Fontes: [manual PagFor Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor), seções 4.3--4.4, 5.1--5.4 e G013--G016.

## Critérios de aceite

- Uma OP atual gerada pelo próprio adaptador pode ser cancelada por referência
  sem alterar A/B além de movimento e sequenciais permitidos.
- Um retorno `C/20/10/045` A/B/Z expõe os mesmos campos de
  `SicrediAccountReturnPayment` e só baixa com a validação estrita existente.
- OP com câmara diferente de `000`, grupo incompleto, forma/versão errada,
  valores ou autenticação inválidos continua disponível para conferência ou é
  rejeitada na fronteira física apropriada; nunca gera baixa indevida.
- As formas `01` e `41` permanecem inalteradas.
- A documentação continua exigindo homologação de remessa e retorno reais.
