# Retorno em conta Unicred — design

## Objetivo

Adicionar um leitor de conferência para retorno de pagamentos em conta da
Unicred Cooperativa, compatível com a leitura específica implementada pelo
ACBr.

## Escopo

- API pública: `parse_unicred_account_return(content: bytes)`.
- Aceitar somente banco `136`, arquivo `103`, retorno `2`, serviço `C/20`,
  lote `042` e formas `01`, `03` e `41`.
- Ler A, B convencional, B Pix e C com os offsets do
  `TArquivoR_UnicredCooperativa`.
- Preservar D, E, F e Z como complementos físicos brutos e repetíveis, na
  ordem encontrada após A.
- Validar registros de 240 bytes, sequenciais, envelopes e contagens de lote
  e arquivo, aceitando Ctrl-Z terminal.

## Fora do escopo

- Baixa automática, homologação bancária, arquivo real de produção e qualquer
  interpretação de Z.
- Forma Pix `45` no envelope; B Pix pode ser preservado caso ocorra dentro de
  um retorno das formas aceitas, mas não valida um contrato Pix.
- Segmentos G/H, DDA, extrato, manutenção e HSBC.

## Modelo

O módulo terá tipos próprios para o pagamento Unicred, B Pix e complemento
bruto. Reutilizará os tipos já existentes de B convencional e C de
`_acbr_account_return`, além da infraestrutura CNAB-240 compartilhada.

O A expõe o nome de apenas 20 posições (44–63), como o leitor Delphi, e
mantém as dez posições seguintes separadas. Também expõe `ted_purpose` de
220–224. O B Pix mantém mensagem 128–226, código UG 227–232 e ISPB 233–240;
não tenta extrair TXID, chave ou ocorrências desses campos.

Todos os pagamentos retornam `is_settled=False`.
