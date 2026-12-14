# Decodificação do retorno FGTS W1 Caixa

## Intenção

Completar o retorno de arrecadação Caixa para expor em campos estruturados o
segmento `W1` de FGTS. O ERP poderá conciliar os dados retornados sem repetir
o layout CNAB, preservando a linha W integral para auditoria.

## Estado atual

`parse_caixa_concession_return()` já aceita `O → W* → Z?`, preserva todo W em
`raw_w_complements` e bloqueia `is_settled` quando existe W. A remessa Caixa
gera W1 local, e o leitor compartilhado `_read_fgts_w1_return()` já reconhece
o mesmo perfil W19/01, mas o adaptador Caixa ainda não expõe o objeto tipado.

## Abordagens consideradas

1. Conservar apenas a linha bruta: preserva a auditoria, mas repassa os
   offsets ao consumidor.
2. Criar parser/tipo Caixa próprio: criaria duplicação porque a estrutura W1
   é a mesma do leitor compartilhado.
3. Reutilizar o leitor W1 e manter o bruto: escolhida, pois trata as
   particularidades Caixa como valores de retorno, não como estrutura nova.

## Desenho escolhido

`CaixaConcessionReturnPayment` receberá ao fim o campo
`fgts_w1_complements`, uma tupla de `FGTSW1ReturnComplement` com padrão `()`.
O adaptador aplicará `_read_fgts_w1_return()` somente a cada W já agrupado e
preservará `raw_w_complements` sem alteração. W não-W1, W19 com tributo
diferente de `01` ou campos incompletos continuará disponível somente em
bruto.

O retorno Caixa preenche receita com seis espaços, tipo `"1 "` para CNPJ e
`"4 "` para CEI de 12 posições alinhado à esquerda. O leitor deve preservar
`revenue_code == ""`, os tipos com espaço e a inscrição sem os espaços finais;
nenhuma validação semântica será adicionada. Qualquer W já mantém
`is_settled=False` e essa regra não muda.

## Layout confirmado

O MO37270 define W1 com `W19`, tributo FGTS `01` em 177–178, receita vazia em
179–184, contribuinte em 185–200, identificador FGTS em 201–216, lacre em
217–225, DV em 226–227 e ocorrências em 231–240. A diferença Caixa está nos
valores dos campos, não nos offsets do CNAB 240.

Fonte: [MO37270 Caixa, segmento W/W1](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=29).

## Fora de escopo

- Alterar o escritor W1 local Caixa ou o leitor compartilhado.
- Interpretar W não-W1 ou W1 com identificador diferente de `01`.
- Validar receita, documento, identificador FGTS, lacre ou DV retornados.
- Alterar remessa, critérios de baixa, manutenção ou outros bancos.
- Prometer homologação bancária ou baixa automática.

## Critérios de aceitação

- W19/01 expõe todos os campos no tipo reutilizável.
- Receita vazia e tipos Caixa `"1 "`/`"4 "` são preservados como recebidos.
- `raw_w_complements` mantém todos os W simultaneamente.
- Mais de um W1 mantém ordem física; W desconhecido fica somente bruto.
- O/Z convencional sem W mantém a baixa existente.
- W/W1 continua sem baixa automática e a documentação registra a homologação
  pendente.
