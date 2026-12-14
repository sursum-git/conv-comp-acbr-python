# FGTS Caixa O + W1 — desenho

## Objetivo

Adicionar ao PagFor Caixa (104) a inclusão de `FGTSPayment` em pares físicos
O+W1, para o convênio arrecadador `0181` e as receitas `0418` e `0604`. O
retorno Caixa passa a tolerar e preservar W, mas não autoriza baixa automática
para guias FGTS.

## Fonte e perfil

O [MO37270 v036 da CAIXA](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=29)
define o arquivo `080`, lote `C/22/11/041`, compromisso da empresa `01`, um
O seguido de W1 para FGTS `0181`/receitas `418` ou `604`. O identificador
`0181` pertence ao código de barras (posições 16–19), não a
`Company.agreement_code`.

Não confundir esse convênio com o `0182` da norma FEBRABAN. O manual Caixa
publicado não o particulariza; `0327`, `0337` e `0345` permanecem rejeitados
até haver confirmação do convênio Caixa. Não gravar indicador de débito `01`
em cabeçalho: esse campo não existe neste perfil Caixa.

## O e W1 Caixa

O reutiliza o serializador de arrecadação: código de barras de 44 dígitos,
arrecadador, vencimento, data de pagamento, valor, Seu Número numérico e
consecutivo, Nosso Número em branco e reservas em branco.

W1 é local à Caixa e tem 240 bytes:

| Posições | Conteúdo |
| --- | --- |
| 1–16 | `104`, lote, detalhe 3, sequencial, `W19` |
| 17–176 | 160 espaços |
| 177–178 | `01` (FGTS) |
| 179–184 | seis espaços — receita não é serializada |
| 185–186 | tipo contribuinte Caixa: `1 ` CNPJ ou `4 ` CEI |
| 187–200 | contribuinte alinhado à esquerda, sem zero à esquerda artificial |
| 201–216 | identificador FGTS, 16 dígitos obrigatório |
| 217–225 / 226–227 | lacre / DV do lacre, opcionais |
| 228–240 | 13 espaços |

O helper compartilhado `_fgts_w1_segment` não pode ser usado: ele escreve a
receita em 179–184, usa tipos `01`/`04`, completa identificadores com zeros e
exige lacre. Esse é o comportamento genérico/ACBr, incompatível com Caixa.

O escopo de contribuinte é conservador: CNPJ válido de 14 dígitos, CEI de 12
dígitos ou ambos os campos vazios. CNPJ grava `1 ` e CEI `4 `; o identificador
ocupa X(14), portanto CEI recebe dois espaços à direita. Outros domínios
listados pelo manual aguardam arquivo homologado.

## Validações

- Receitas normalizadas: somente `0418` e `0604`.
- Código de barras: 44 dígitos, inicia em `8`, usa o segmento FGTS `5`, tem
  identificador `0181` nas posições 16–19, indicador monetário `6` ou `8`,
  DAC geral válido e valor compatível com `payment_amount`.
- `payer_reference`: numérico, positivo, até 20 posições e consecutivo no
  lote; `our_number` vazio; vencimento, data e valor obrigatórios.
- Identificador FGTS: 16 dígitos, base de 14 e dois DVs módulo 11 em cascata.
  Para DV1, pesos `7..2,9..2`; para DV2 (base+DV1), `8..2,9..2`; resto 0/1
  resulta em DV 0. O exemplo oficial `0000000187963460` deve ser aceito.
- Lacre e DV são opcionais e, se presentes, são texto ASCII imprimível de
  até 9 e 2 posições. Não inventar algoritmo de DV de lacre.

O lote é exclusivo de FGTS, tem no máximo 49.999 guias, produz dois detalhes
por guia e soma financeiramente apenas O. Cancelamento/manutenção FGTS fica
fora de escopo.

## Retorno

O leitor atual só aceita grupos O/Z. Passar a agrupar O/W/Z, preservar cada W
em `CaixaConcessionReturnPayment.raw_w_complements` e manter
`is_settled=False` quando houver W. O novo campo terá padrão `()` para manter
compatibilidade de construção; não interpretar W nem prometer baixa até haver
retorno Caixa homologado.

## Verificação e documentação

Cobrir offsets O/W, receitas, CNPJ/CEI/vazio, DVs do identificador, lacres
opcionais, código de barras, sequências/trailers/totais, atomicidade, misturas,
limite, cancelamento recusado, exemplo CLI e retorno O/W/Z sem baixa. Atualizar
README e matriz para 0181, 0418/0604, W local, retorno conservador e
homologação obrigatória.
