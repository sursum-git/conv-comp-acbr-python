# Decodificação do retorno FGTS W1 Sicoob

## Intenção

Completar a leitura do retorno de arrecadação Sicoob para expor os campos de
um segmento `W1` de FGTS. O ERP poderá conciliar receita, contribuinte,
identificador FGTS e lacre sem repetir o leiaute CNAB, mantendo o complemento
bruto para auditoria.

## Estado atual

`parse_sicoob_concession_return()` já agrupa `O → W* → Z?`, preserva cada W
em `tax_complements` e bloqueia `is_settled` quando há qualquer W. A remessa
Sicoob já gera W1 (`W19`) para `FGTSPayment`, e o leitor comum
`_read_fgts_w1_return()` já decodifica o perfil W19/01 usado pelos bancos que
seguem o padrão CNAB.

## Abordagens consideradas

1. Manter somente `tax_complements`: compatível, mas obriga cada consumidor a
   conhecer offsets CNAB.
2. Criar um parser novo e específico Sicoob: duplicaria o formato W1 já
   confirmado e aumentaria o risco de divergência entre bancos.
3. Reutilizar o leitor W1 confirmado e conservar o complemento bruto:
   escolhida, pois expõe dados úteis sem atribuir semântica a W desconhecido.

## Desenho escolhido

`SicoobConcessionReturnPayment` receberá, ao final, o campo
`fgts_w1_complements`, uma tupla de `FGTSW1ReturnComplement` com padrão `()`.
O parser derivará a tupla de cada W já agrupado usando
`_read_fgts_w1_return()`. `tax_complements` continuará idêntico para
compatibilidade e auditoria; W de outro subtipo, uso ou tributo ficará somente
nele.

Não haverá alteração no algoritmo de baixa: qualquer W já mantém
`is_settled=False`. Os campos estruturados são diagnósticos até haver retorno
real homologado pelo Sicoob.

## Layout confirmado

O guia Sicoob prevê W para FGTS dos convênios Caixa 0181/0182 e informa que o
retorno é a remessa acrescida do resultado de processamento. O perfil W1
compartilhado usa complemento/uso `19`, identificador de tributo `01` nas
posições 177–178, receita 179–184, contribuinte 185–200, identificador FGTS
201–216, lacre 217–225, DV 226–227 e ocorrências 231–240.

Fontes: [Guia Sicoob, W e retorno](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=33) e [layout CNAB 240 FEBRABAN, W1](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2031_07_2023.pdf#page=46).

## Fora de escopo

- Interpretar W não-W1 ou W1 com identificador diferente de `01`.
- Validar semanticamente receita, documento, identificador FGTS, lacre ou DV
  devolvidos pelo banco.
- Mudar remessa, critérios de baixa, manutenção ou APIs de outros bancos.
- Prometer homologação bancária ou baixa automática.

## Critérios de aceitação

- W19/01 expõe todos os campos confirmados por meio do tipo reutilizável.
- `tax_complements` preserva simultaneamente todo W bruto.
- Mais de um W1 é mantido na ordem física; W desconhecido não entra na tupla
  tipada.
- O/Z convencional continua apto à baixa sob as regras existentes.
- Qualquer W/W1 mantém a baixa automática bloqueada.
- README e matriz de cobertura explicam a estrutura e o limite de homologação.
