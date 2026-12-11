# Pix Bradesco por dados bancários — design

## Intenção

Permitir ao `BradescoPagForGenerator` emitir Pix de fornecedor sem chave,
usando os dados da conta do favorecido no modo de iniciação `05` do Multipag.
Isso reaproveita o modelo `PixTransferPayment` já usado pelos demais modos Pix.

## Escopo e contrato

- Em Bradesco, `PixTransferPayment.pix_key=None` seleciona a iniciação `05`.
- O favorecido continua sendo um `Beneficiary` com banco, agência, dígitos,
  conta e tipo de conta. Tipos aceitos: `01`, `02` e `03`.
- CPF/CNPJ do favorecido, ISPB de exatamente oito dígitos (inclusive
  `00000000`) e tipo de conta são validados por `_pix_banking_data`.
- Chaves Pix existentes preservam exatamente os modos `01`, `02` e `04` e a
  atual rejeição de chave CPF/CNPJ no Bradesco. String vazia não é dados
  bancários e continua inválida.
- O modo permanece no lote Pix `C/20/45/045`, com arquivo `089` e indicador
  de débito `01`; pode coexistir com pagamentos Pix por chave no mesmo lote.

## Serialização

O segmento A reutiliza o bloco comum de dados bancários: documento em
178–191, ISPB em 192–199, tipo da conta em 200–201 e 16 espaços finais.

No segmento B do modo `05`, grava-se `05 ` em 15–17, a inscrição em 18–32,
TXID opcional em 33–67, mensagem opcional em 68–127, tipo da conta em
128–129, 97 espaços, seis zeros em 227–232 e ISPB em 233–240. O manual
rotula a reserva SIAPE como sete dígitos, mas suas posições físicas deixam
seis antes do ISPB; a implementação preserva o registro de 240 posições já
adotado pelo gerador.

## Reaproveitamento

Extrair do helper Pix a normalização compartilhada de TXID e mensagem. O
helper de chave continua responsável somente pelos modos de chave, evitando
que uma regra Bradesco amplie a semântica de todos os bancos.

## Paridade ACBr

O escritor Delphi seleciona `tcpDadosBancarios`, mas reaproveita `PixChave`
na faixa B 128–226; com chave vazia, não grava o tipo da conta. O Python usa
o `account_type` estruturado para preencher B 128–129, pois isso é o que o
manual Multipag G101 determina. A diferença é deliberada e deve ser
homologada no convênio.

## Alternativas consideradas

1. Duplicar a formatação de TXID/mensagem no Bradesco: simples, mas cria
   divergência com os Pix existentes.
2. Extrair somente a parte comum de TXID/mensagem e montar B05 no Bradesco:
   escolhida; reaproveita comportamento sem generalizar um leiaute bancário.
3. Tornar `_transfer_b_fields` genérico para todos os modos: rejeitada, pois
   os offsets e regras de B variam por banco.

## Fora do escopo

Não são alterados os modos por chave, o leitor de retorno, o segmento C
opcional, regras para PSP sem COMPE ou conta sem agência/DV, nem a homologação
do convênio Bradesco.

## Fontes

- [Manual Multipag Bradesco v6 — A e B](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=18)
- [Manual Multipag Bradesco v6 — G100/G101](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=99)
