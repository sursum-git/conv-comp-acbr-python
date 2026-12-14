# Banrisul: retorno de arrecadação O/W/Z

## Objetivo

Ler retornos BanriPag de contas e tributos com código de barras para
conferência manual, expondo o segmento O e os complementos W e Z.

## Escopo

- arquivo BanriPag `041`, versão `107`;
- lote de arrecadação `C/22/11/107`;
- um O seguido de zero ou mais W e de no máximo um Z;
- campos do O: código de barras, concessionária, datas, valor, referências,
  reservado e ocorrências;
- W bruto, ocorrências de W e autenticação Z disponíveis ao chamador;
- decoder interno reutilizável das posições comuns de O, migrando os leitores
  Caixa, Sicoob, Santander e Bradesco sem mudar suas APIs públicas.

## Fora de escopo

- baixa automática, inclusive quando O contém ocorrência `00`;
- interpretação semântica de W, que não é descrito no manual BanriPag;
- alteração ou exclusão de agendamentos;
- pagamentos sem código de barras ou outras formas de lote.

## Regras confirmadas

O ocupa as posições 18--61 (código), 62--91 (concessionária), 92--99
(vencimento), 100--107 (pagamento), 108--122 (valor), 123--142 (seu número),
143--162 (nosso número), 163--230 (reservado) e 231--240 (ocorrências). O
lote usa serviço `22`, forma `11` e versão `107`; o arquivo também é `107`.
O Z é opcional e único por pagamento, com índice de rastreabilidade e duas
autenticações. O manual não especifica W nesse retorno; ele será preservado
sem interpretação.

Fonte: [manual BanriPag CNAB 240](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf),
seções de O, Z e trailers.

## Decisões

- A API será `parse_banrisul_concession_return(content: bytes)` e não aceitará
  parâmetros de produção ou baixa.
- Todos os pagamentos retornam `is_settled=False`.
- O agrupamento físico explícito `O/W*/Z?` rejeitará complemento sem O,
  duplicado ou fora de ordem.
- A validação estrutural do arquivo e a leitura da autenticação reutilizam a
  infraestrutura BanriPag existente; a validação de lote será específica de
  arrecadação.
- Os campos posicionais comuns de O serão centralizados em helper interno e
  adotados pelos leitores existentes que usam o mesmo layout.

## Risco aceito

Não há amostra real do convênio BanriPag nem especificação de W. A entrega
preserva o conteúdo para análise e não toma nenhuma decisão financeira.
