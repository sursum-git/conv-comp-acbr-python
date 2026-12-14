# Decodificação do retorno FGTS W1 Santander

## Intenção

Completar a leitura do retorno de arrecadação Santander para que um segmento
`W1` de FGTS seja disponibilizado em campos estruturados. O ERP poderá
conciliar a evidência fiscal retornada sem repetir offsets CNAB, mantendo o
registro W original para auditoria.

## Estado atual

`parse_santander_concession_return()` já agrupa `O → W* → Z?`, preserva W em
`raw_w_complements` e bloqueia `is_settled` quando há W. A remessa Santander
já produz W1 (`W19`) para `FGTSPayment`; o leitor compartilhado
`_read_fgts_w1_return()` reconhece seu perfil W19/01, mas o adaptador Santander
ainda não o expõe.

## Abordagens consideradas

1. Conservar somente o W bruto: não quebra consumidores, mas obriga cada ERP a
   decodificar o layout.
2. Criar parser próprio Santander: duplicaria o formato já confirmado pelo
   leitor compartilhado e criaria risco de divergência entre adaptadores.
3. Reutilizar o leitor W1 e conservar o bruto: escolhida, porque entrega os
   campos confirmados sem estender semântica a variantes de W.

## Desenho escolhido

`SantanderConcessionReturnPayment` receberá ao fim o campo
`fgts_w1_complements`, uma tupla de `FGTSW1ReturnComplement` com padrão `()`.
O parser aplicará `_read_fgts_w1_return()` a cada W já agrupado e preservará
`raw_w_complements` sem alteração. W de outro subtipo, uso ou tributo
continuará somente em bruto.

O Santander serializa o W1 FGTS com receita `000000`, CNPJ tipo `02` e CEI
tipo `04`. O leitor não valida esses dados de negócio, portanto deve expô-los
como recebidos. A baixa continuará inalterada: a condição existente exige
ausência de W, então qualquer W/W1 mantém `is_settled=False`.

## Layout confirmado

O manual Santander v11.7 define W como complemento de O em remessa e retorno
e especifica W1/FGTS com complemento/uso `19` e tributo `01`. Os campos são:
receita 179–184, tipo e inscrição do contribuinte 185–200, identificador FGTS
201–216, lacre 217–225, DV 226–227 e ocorrências 231–240.

Fonte: [Layout de pagamentos Santander v11.7, W/W1](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=30).

## Fora de escopo

- Interpretar W não-W1 ou W1 com identificador diferente de `01`.
- Validar receita, documento, identificador FGTS, lacre ou DV devolvidos.
- Alterar remessa, critérios de baixa, manutenção ou outros bancos.
- Prometer homologação bancária ou baixa automática.

## Critérios de aceitação

- W19/01 expõe todos os campos por meio do tipo compartilhado.
- A receita Santander `000000` e os tipos `02`/`04` são preservados como
  recebidos.
- Todo W segue em `raw_w_complements`; W desconhecido não entra na tupla
  tipada.
- Mais de um W1 preserva a ordem física.
- O/Z convencional permanece apto à baixa nas regras atuais.
- W/W1 permanece manual e a documentação explica a homologação pendente.
