# Captura DDA Banrisul — Design

## Objetivo

Adicionar leitura de retorno de captura DDA Banrisul como API de conferência.
A entrada é um arquivo CNAB 240 exclusivo do banco 041, com arquivo versão
084 ou superior e lote de informação I/03 versão 022 ou superior.

## API pública

O módulo pagfor.banrisul_dda_return expõe:

- parse_banrisul_dda_return(content: bytes) -> BanrisulDdaReturn
- BanrisulDdaReturn, BanrisulDdaReturnBatch, BanrisulDdaReturnTitle
- BanrisulDdaReturnParty, BanrisulDdaReturnH, BanrisulDdaReturnY03 e
  BanrisulDdaReturnPayer

Os modelos são dataclasses imutáveis com slots. Cada título contém H e Y03
obrigatórios e raw_segments com as três linhas físicas.

## Estrutura e validação

O arquivo deve terminar exatamente em CRLF seguido de 0x1A. Cada registro
tem 240 bytes, CRLF obrigatório e banco 041. O header de arquivo é retorno,
tem versão numérica maior ou igual a 084; o trailer tem lote 9999, contagens
de lotes/registros e reservas previstas.

Cada lote declara I/03, duas posições brancas, versão numérica maior ou igual
a 022 e os preenchimentos de conta/reserva do DDA Banrisul. O trailer do lote
declara contagem física, soma nominal e soma da quantidade de moeda.

Todo título tem estritamente G, H e Y-03 nessa ordem, com sequência física
contínua. Os três compartilham o movimento 01, 02 ou 31. O evento 02 é
preservado como baixa pelo cedente, mas nunca cria estado financeiro.

G expõe título, beneficiário, vencimento, moeda, valores, descontos, juros e
protesto. H expõe avalista, descontos 2/3, multa, abatimento e duas mensagens.
Y-03 expõe a identificação e endereço do sacado. Valores de moeda 09 usam
duas casas; em moeda diferente de 09 o valor nominal deve ser zero e a
quantidade de moeda usa cinco casas.

## Segurança e compatibilidade

A API não recebe production, não cria is_settled, não baixa, não agenda e não
deduplica títulos ou eventos. Datas e valores brutos ficam expostos mesmo
quando a conversão semântica não for possível.

O parser reutiliza somente os auxiliares estáveis de _cnab240_return para
registros, grupos físicos e conversões. Não refatora APIs DDA existentes nem
importa parsers de outro banco, porque Banrisul exige H/Y-03 e delimitador de
arquivo próprios.

## Operação

O leiaute público é antigo; sua aceitação atual depende de convênio DDA
habilitado e de homologação com retorno real anonimizado. A documentação deve
deixar claro que DDA não é o J53 financeiro nem confirmação de quitação.

