# PagFor Banco do Brasil — DARF comum (N/N2)

## Intenção

Permitir que o integrador informe um DARF comum como objeto Python e receba
uma remessa CNAB 240 Banco do Brasil com o registro N na variante N2 correta.

## Objetivos

- Criar o modelo imutável `DarfPayment`.
- Gerar um registro N, com os campos complementares da variante N2 e o
  identificador `16`.
- Aceitar código de receita, identificação do contribuinte, período, referência,
  principal, multa, juros e vencimento.
- Manter o formato de remessa de 240 posições, ASCII e CRLF, com serviço `98`
  e forma de lançamento `16` para DARF comum.
- Produzir diagnósticos sem gerar conteúdo parcial quando houver dado inválido.
- Incluir exemplo executável e testes de posições, totais e validação.

## Não objetivos

- Não implementar GPS (N1), DARF Simples (N3), GARE (N4), IPVA/licenciamento
  (N5/N6/N7), DARJ (N8), demais tributos ou retorno/conciliação.
- Não calcular código de receita, principal, multa ou juros: esses valores são
  responsabilidade do ERP.
- Não substituir homologação do arquivo pelo Banco do Brasil.

## Abordagens consideradas

1. O modelo específico `DarfPayment` segue o leiaute N2 do Banco do Brasil e
   permite validar as regras próprias do DARF. Esta foi a abordagem escolhida.
2. Modelo genérico para todos os tributos: adia o primeiro uso e mistura regras
   distintas de GPS, GARE e IPVA.
3. Expor registros CNAB brutos: transferiria ao integrador a montagem e a
   validação do layout.

## Arquitetura

`DarfPayment` será incluído na união de pagamentos de `PaymentRemittance`.
O gerador do Banco do Brasil escolherá uma remessa exclusiva de DARF comum,
com serviço `98`, forma `16` e um único registro físico N por pagamento. Esse N
reutilizará seus campos comuns (tipo e código de movimento, referências e nome
do contribuinte). Na sequência, o complemento N2 inclui receita (6), tipo de
inscrição (`01` para CNPJ e `02` para CPF), contribuinte (14), identificador
`16`, período (8), referência (17), principal/multa/juros (15 cada),
vencimento (8), complemento reservado (18) e zeros reservados (10).
[Manual de pagamentos CNAB 240 do Banco do Brasil, páginas 8, 15 e 17](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=8).

Campos monetários usarão `Decimal` e datas usarão `date`. CPF/CNPJ e códigos
deverão ser fornecidos somente com dígitos e serão validados por largura. O
valor do pagamento é a soma de principal, multa e juros. O trailer do lote
acumula os valores dos pagamentos e informa a quantidade de registros. O
trailer do arquivo informa as contagens de lotes e registros.

## Critérios de aceite

- Um DARF válido gera registros 0, 1, N, 5 e 9, todos com 240 posições.
- O registro N traz os campos N2 e o literal `16` nas posições esperadas.
- O trailer do lote registra o total financeiro e os contadores consideram um N por DARF.
- O trailer do arquivo informa a quantidade de lotes e registros.
- CPF/CNPJ, receita, referência, datas e valores inválidos retornam
  diagnóstico e `content=None`.
- Os fluxos já publicados de conta, boleto e PIX permanecem sem alteração.
- O exemplo demonstra geração local; a aceitação bancária permanece sujeita à
  homologação BB.
