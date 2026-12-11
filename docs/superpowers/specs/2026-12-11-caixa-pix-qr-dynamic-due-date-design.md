# Pix QR dinâmico com vencimento — Caixa

## Intenção

Permitir que `CaixaPagForGenerator` gere a forma `47` para pagamento de
cobrança Pix QR dinâmico com vencimento. O contrato usa o `BoletoPayment`
existente, evitando um novo modelo e reaproveitando a serialização comum de J
e J52.

## Contrato público

- Use `BoletoPayment` em arquivo e lote exclusivos. Informe `due_date`,
  `payment_date`, valores positivos para `title_amount` e `payment_amount`, além dos
  ajustes em `discount` e `addition`. Use `payer_reference` numérico de 1 a
  999999, consecutivo no lote, e deixe `our_number=""`.
- Informe em `pix_key` a `location` dinâmica sem protocolo, de até 77
  caracteres. O segmento `cobv` deve preceder o token final. Os tokens `.`
  e `..` são rejeitados. Preserve maiúsculas e minúsculas da URL. O campo
  físico do J52 tem 79 posições.
- `pix_txid` é opcional e aceita até 30 caracteres ASCII imprimíveis.
  Use o identificador fornecido pela integração da cobrança. Omita o
  marcador `***` do BR Code, que o gerador trata como ausência de TXID.
- Somente convenente pessoa jurídica pode enviar a forma `47`. `payer` deve
  representar a mesma inscrição e o mesmo nome normalizado da `Company`, pois
  o J52 identifica o pagador do convênio.
- `barcode` aceita entrada vazia, 44 espaços ou 44 zeros e sempre é emitido
  como 44 zeros. `sacador_avalista` não é aceito no J52 Pix.
- Chaves estáticas, URLs imediatas, valores ou vencimento ausentes e QR na
  API de cancelamento continuam rejeitados.

## Serialização

O arquivo usa `080`, lote `C/20/47/041` e `PIX` nas posições 172–174 do
header. Cada pagamento gera J e J52, sem J53. O J grava movimento `000`,
44 zeros em 18–61, vencimento/valores normais, referência em 183–188, Nosso
Número em branco e moeda `09`. O J52 grava espaços em 15–17, `52` em 18–19,
as partes em 20–131, a URL em 132–210 e o TXID ou espaços em 211–240.

Os trailers usam a contagem física dos pares J/J52 e somam o valor uma vez
por pagamento. Um arquivo/lote de QR não pode ser misturado com formas 30 ou
31, pagamentos em conta ou tributos.

## Reaproveitamento

Um helper Pix compartilhado valida a `location` CobV. O adaptador Caixa usa
`_boleto_segments` com formatadores Caixa, `qr_blank_barcode`, `optional_txid`
e movimento J52 em branco. A montagem específica só normaliza o código de
barras, confere a identidade do pagador e seleciona a forma 47.

## Alternativas consideradas

1. Montar J/J52 integralmente no adaptador: rejeitada, duplicaria validação,
   totais e sequenciamento do núcleo de boleto.
2. Reutilizar `_boleto_segments` e adicionar um adaptador curto para forma
   47: escolhida; preserva regras comuns e deixa particularidades Caixa
   explícitas.
3. Aceitar qualquer URL dinâmica de até 79: rejeitada; a estrutura física da
   Caixa é maior que o limite de 77 e não identifica cobrança com vencimento.

## Paridade ACBr e limites

O escritor Caixa do ACBr aceita a forma 47, mas não marca `PIX`, não normaliza
o código de barras e substitui URL/TXID por sacador ou avalista. O núcleo
genérico escreve URL/TXID, porém grava movimento onde a Caixa exige espaços.
Esta implementação segue o MO37270 e o Manual de Padrões do Pix. A cobertura
inclui somente a inclusão. Cancelamento e leitura de retorno da forma 47
ficam fora do escopo. A homologação do convênio permanece pendente.

## Fontes

- [MO37270 Caixa — QR Pix, J/J52 e trailers](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=6)
- [Manual de Padrões do Pix — formato da location](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf#page=10)
