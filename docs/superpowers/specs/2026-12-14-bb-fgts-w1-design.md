# Banco do Brasil: FGTS O+W1

## Objetivo

Permitir que `PagForGenerator().generate()` gere guias FGTS do Banco do
Brasil em lote exclusivo O/W1, para o convênio Caixa `0182` e as receitas
de parcelamento confirmadas pelo leiaute.

## Escopo

- aceitar `FGTSPayment` em arquivo e lote BB `003/C/98/11/003`;
- gerar, por guia, O seguido fisicamente de W1;
- aceitar apenas código de barras do convênio `0182` e receitas `0327`,
  `0337` e `0345`, incluindo a grafia curta normalizada a quatro dígitos;
- preservar os campos já modelados de `FGTSPayment` para CNPJ ou CEI;
- contar O e W1 nos trailers, mas somar somente o valor de O;
- limitar o lote a 49.999 guias;
- manter o restante das modalidades BB sem mudança de API ou bytes.

## Fora de escopo

- convênio `0181`, que o manual BB proíbe por arquivo;
- cancelamento, alteração de agendamento, retorno ou baixa automática de
  FGTS;
- inferir o convênio Caixa a partir de `Company.agreement_code`;
- suportar receitas não documentadas ou misturar FGTS com outra modalidade.

## Regras confirmadas

O perfil é `001/C/98/11/003`. O usa as mesmas posições da arrecadação BB:
código de barras 18--61, concessionária 62--91, datas 92--107, valor
108--122 e referências 123--162. W1 ocupa a sequência física seguinte,
com `W19`, 160 espaços, tributo `01`, receita em 179--184, tipo/inscrição
em 185--200, identificador em 201--216, lacre em 217--225, DV em 226--227,
três espaços e ocorrências `0000000000` em 231--240.

O código de convênio da guia é extraído do código de barras; ele não é o
convênio contratual da empresa. O padrão FEBRABAN exige O+W para 0182 nas
receitas `0327`, `0337` e `0345`.

Fontes: [manual BB, lote O/W/W1](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=8),
[padrão FEBRABAN, nota G029](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2010%20-%2030_08_2022_2.pdf#page=46)
e os escritores ACBr `PagFor.BancodoBrasil.GravarTxtRemessa.pas` e
`CNAB240.GravarTxtRemessa.pas`.

## Decisões

- A API pública permanece `PagForGenerator`; não haverá um gerador ou modelo
  BB novo.
- `banco_do_brasil.py` terá um adaptador privado que monta O e chama o helper
  W1 compartilhado com ocorrência configurável.
- `_fgts_w1_segment` passará a aceitar ocorrências finais internas, com o
  padrão atual em branco. Assim Bradesco, Sicoob e Santander mantêm seus
  bytes, e somente o BB usa dez zeros.
- O número sequencial será baseado nos detalhes físicos já emitidos, evitando
  colisão entre O e W1.

## Alternativas consideradas

1. Duplicar o serializador W1 no BB: descartado, porque diverge da validação
   já consolidada de CNPJ/CEI, identificador, lacre e DV.
2. Parametrizar a ocorrência final do helper compartilhado: escolhido; muda
   apenas a diferença posicional confirmada do BB e preserva o padrão atual.
3. Alterar o helper para todos os bancos emitirem zeros: descartado, pois os
   perfis já publicados usam os treze espaços atuais e não há fonte para
   alterá-los.

## Risco aceito

Há fonte oficial para o leiaute, mas não há remessa homologada do convênio.
A documentação e o código exigirão homologação antes de produção.
