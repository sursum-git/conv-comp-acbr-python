# Banco do Brasil — Segmento B convencional opt-in

## Intenção

Permitir que uma remessa de crédito em conta ou TED/DOC do Banco do Brasil
inclua o segmento B convencional do favorecido quando o convênio o exigir,
sem alterar nenhum arquivo já gerado por padrão.

## Objetivos

- Acrescentar `bb_conventional_b: bool = False` a `AccountPayment`.
- No gerador BB, emitir um B imediatamente após cada A cujo pagamento tenha a
  opção ativada, para as formas já suportadas `01` e `03`.
- Reutilizar a inscrição CPF/CNPJ já validada em `Beneficiary.tax_id`; os
  campos opcionais sem modelo público permanecem nos valores neutros
  documentados pelo BB (brancos ou zeros).
- Contar o B como registro físico no lote e arquivo, mantendo a soma financeira
  em um único A por pagamento.
- Manter a saída byte a byte para o valor padrão `False`.

## Decisão

Três abordagens foram consideradas:

1. Emitir B sempre: descartada porque mudaria arquivos existentes e porque o
   segmento é opcional no convênio.
2. Expor agora todos os campos opcionais de endereço e financeiros de B:
   descartada neste recorte; o manual os marca como não tratados pelo BB e não
   há contrato Python nem amostra homologada para eles.
3. Usar uma flag explícita e serializar a identificação já disponível:
   escolhida. É reversível, cobre a necessidade operacional conhecida e cria
   um ponto único para expandir o payload depois.

`bb_conventional_b=True` é exclusivo do escritor do Banco do Brasil; os
demais adaptadores o ignoram, como já ocorre com outros dados específicos de
convênio. A opção é incompatível somente com TED por ISPB (câmara `988`) no
mesmo pagamento, que já usa um B próprio. Um lote da forma `03` pode conter
um TED convencional com B e outro TED `988` sem a flag.

## Layout e compatibilidade

O B usa `001`, lote `0001`, tipo `3`, segmento `B`, inscrição do favorecido
em 18–32, reservas alfanuméricas em branco, valores opcionais em zero, aviso
`0`, UG `000000` e ISPB em branco. Em particular, ficam em branco
15–17, 33–62, 68–117, 123–127, 211–225 e 233–240; recebem zero 63–67,
118–122 e 128–210. A posição 18 recebe `1` (CPF) ou `2` (CNPJ), e 19–32
recebe a inscrição alinhada à direita com zeros. O manual BB de julho de 2019
indica brancos em 9–13; o escritor ACBr `2784a56` incrementa esse sequencial.
Este recorte reproduz o ACBr, registra a divergência na documentação e exige
homologação do convênio antes de produção.

O B de TED por ISPB existente permanece inalterado: preserva o ISPB em
233–240 e seu comportamento atual de sequenciamento. Antes de formar um
registro, o gerador rejeita o lançamento que levaria o lote a mais de 99.999
detalhes físicos; assim, um lote com B adicional não chega a formatar uma
sequência de seis posições.

## Fora de escopo

- Payload completo de endereço, vencimento, descontos, mora, multa ou código
  documental de B.
- Segmento C, múltiplos B por pagamento e B para Pix, boletos ou tributos.
- Alterações no leitor de retorno e alegação de homologação bancária.

## Critérios de aceitação

- Crédito BB interno, TED comum e DOC histórico com a flag geram A seguido de B,
  com posições, sequências e trailers corretos.
- Uma mistura de pagamentos com e sem flag conserva a sequência física e os
  totais.
- Flag ausente ou `False` preserva a remessa anterior exatamente.
- Valor não booleano e combinação com ISPB retornam diagnóstico atômico com a
  referência do pagamento inválido.
- O limite de 99.999 registros físicos retorna diagnóstico no pagamento que o
  ultrapassa, sem arquivo parcial.
- A suíte completa permanece verde.

## Resultado da implementação

O núcleo foi entregue em `916d67df086a55e1ab4d8b0b1a4a2361c429d77a`.
Ele usa um helper comum para B convencional e B de TED por ISPB, valida a flag
estritamente, preserva as saídas anteriores por hash e interrompe o lote antes
de ultrapassar 99.999 detalhes físicos. Os testes cobriram CPF e CNPJ, formas
01/03, mistura de TED comum e `988`, trailers, totalização e diagnósticos
atômicos. Foram aprovados 527 testes de modelos/BB e 3.261 testes na suíte
completa com `-W error`; a revisão independente não encontrou achados.

Ainda não há arquivo homologado pelo convênio. A divergência do sequencial do
exemplo público e a ausência de payload completo de B exigem homologação antes
do uso em produção.

## Fontes

- [Particularidades BB, segmento B](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=11)
- [Escritor ACBr do Banco do Brasil](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L233-L330)
