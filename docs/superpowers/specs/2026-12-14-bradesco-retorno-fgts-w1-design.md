# Decodificação do retorno FGTS W1 Bradesco

## Intenção

Completar a leitura do retorno de arrecadação Multipag Bradesco para que um
segmento `W1` de FGTS seja disponibilizado em campos estruturados. O ERP poderá
conciliar receita, contribuinte, identificador FGTS e lacre sem reimplementar o
layout CNAB, mantendo o registro original disponível para auditoria.

## Estado atual

`parse_bradesco_concession_return()` já aceita grupos físicos `O → W* → Z?`,
valida o envelope `089/C/22/11/012`, preserva cada W em
`raw_w_complements` e bloqueia `is_settled` quando há W. A remessa Bradesco já
gera W1 (`W19`) para FGTS, mas o retorno ainda não separa seus campos.

## Abordagens consideradas

1. Expor somente o W bruto: preserva o arquivo, mas transfere o leiaute para
   todo consumidor do pacote.
2. Criar um decodificador genérico para qualquer W: extrapolaria o manual,
   pois apenas o W1 de FGTS está confirmado para este fluxo.
3. Decodificar somente W1/FGTS e preservar os demais W brutos: escolhida,
   porque entrega os dados confirmados sem atribuir semântica a variantes ainda
   desconhecidas.

## Desenho escolhido

Em `pagfor._cnab240_fgts`, criar uma dataclass imutável reutilizável
`FGTSW1ReturnComplement` e um leitor interno que reconheça somente um W com
complemento `1`, uso `9` e identificador de tributo `01`. O objeto conterá a
sequência física, identificador de tributo, receita, tipo e identificação do
contribuinte, identificador FGTS, lacre, dígito do lacre e ocorrências.

`BradescoConcessionReturnPayment` ganhará ao final o campo opcional
`fgts_w1_complements`, sem remover nem alterar `raw_w_complements`. Cada W1
reconhecido aparecerá nessa tupla. W de outro subtipo, uso, identificador ou
campos incompletos continuará acessível apenas em bruto; o retorno estruturado
válido não será rejeitado por isso.

FGTS continuará sempre com `is_settled=False`: o parser já exige ausência de W
para baixa, e não há retorno real homologado que permita assumir confirmação
automática.

## Layout confirmado

O Multipag v6 informa W como segmento opcional de retorno para O e obrigatório
no FGTS dos convênios Caixa 0181/0182. Em W1, as posições são: identificador do
tributo 177–178 (`01`), receita 179–184, tipo do contribuinte 185–186,
identificação 187–200, identificador FGTS 201–216, lacre 217–225, dígito do
lacre 226–227 e ocorrências 231–240. As posições 17–176 e 228–230 não recebem
semântica adicional nesta entrega.

Fonte: [Manual Multipag Bradesco v6, W/W1](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=39).

## Fora de escopo

- Interpretar W não-W1 ou W1 com identificador diferente de `01`.
- Validar receita, CNPJ/CEI, lacre ou dígitos de dados devolvidos pelo banco.
- Alterar a remessa FGTS, critérios de baixa, manutenção ou APIs de outros
  bancos.
- Prometer homologação bancária ou baixa automática.

## Critérios de aceitação

- W19/01 expõe todos os campos confirmados nos offsets oficiais.
- W desconhecido ou incompleto é preservado em bruto e não quebra o parser.
- Mais de um W1 é mantido em ordem física.
- Arrecadação convencional O/Z continua apta à baixa sob as regras existentes.
- Qualquer W/W1 mantém a baixa automática bloqueada.
- README e matriz de cobertura explicam o retorno estruturado e a limitação de
  homologação.
