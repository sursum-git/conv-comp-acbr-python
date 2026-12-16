# Retorno de boletos base ACBr — desenho

## Intenção

Converter a leitura base CNAB-240 de boletos do ACBr para CECRED/Ailos,
Cresol, HSBC, Safra e Unicred Cooperativa. A meta é cobrir a conferência de
J/J52/J53/Z em uma única engine, preservando registros físicos desconhecidos
do mesmo grupo sem atribuir aceite ou liquidação ao banco.

## Escopo

Expor as funções públicas abaixo, todas recebendo `content: bytes` e
retornando uma estrutura comum:

- `parse_cecred_boleto_return`
- `parse_cresol_boleto_return`
- `parse_hsbc_boleto_return`
- `parse_safra_boleto_return`
- `parse_unicred_boleto_return`

Aceitar somente retorno CNAB-240 tipo `2`, serviço/lote `C/20` e boletos
convencionais nas formas `30` e `31`. Os perfis de compatibilidade são:

| Banco | Arquivo | Forma/lote |
| --- | --- | --- |
| CECRED/Ailos | `085/088` | `30` ou `31` / `045` |
| Cresol | `133/087` | `30/000` ou `31/040` |
| HSBC legado | `269/020` | `30` ou `31` / `020` |
| Safra | `422/103` | `30` ou `31` / `000` |
| Unicred Cooperativa | `136/103` | `30` ou `31` / `042` |

J abre um grupo físico. J52, J53, J99, B, C, D, 5 e Z só são aceitos depois
de um J, com sequenciais físicos válidos; todos ficam disponíveis como
complementos brutos. A engine normaliza J, J52, J53 e Z. Repetições são
preservadas em tuplas, em vez de inferir semântica bancária. HSBC recebe um
decoder local para os quatro valores de 13 posições com separadores, pois seu
escritor J não usa os offsets monetários genéricos; o restante da estrutura é
compartilhado.

Todos os pagamentos ficam com `is_settled=False`, inclusive ocorrência `00`
e Z. Um Ctrl-Z terminal é aceito. O parser valida 240 posições, banco,
cabeçalho/trailer, sequência, versões, forma e contagens de lote/arquivo.

## Fora de escopo

- formas Pix 47, J52 Pix ou outras extensões bancárias;
- baixa, manutenção, parâmetro de produção ou homologação;
- A/B de transferências, O de arrecadação, N de tributos e qualquer forma
  que não seja `30` ou `31`;
- interpretação de J99, B/C/D/5 além da preservação bruta;
- reproduzir o laço do ACBr que deixa J53 fora do conjunto de complementos.

## Abordagens consideradas

1. Cinco leitores duplicados: descartada, pois todos herdam J/J52/J53/Z da
   base e só divergem no envelope.
2. Uma engine com perfis fixos: escolhida; compartilha offsets e limita a
   promessa a compatibilidade estrutural comprovada.
3. Aceitar qualquer versão CNAB: descartada; esconderia um arquivo de outro
   contrato bancário como se fosse compatível.

## Evidência

Nas fontes atuais, os leitores CECRED, Cresol, HSBC e Safra são subclasses
vazias de `TArquivoR_CNAB240`; a Unicred só sobrescreve A/B/G/H. O leitor-base
implementa J, J52, J53 e Z. Os escritores e testes posicionais atuais do
projeto confirmam os perfis acima; Cresol usa `000` para boleto próprio/30 e
`040` para boleto de outro banco/31. O escritor HSBC usa blocos monetários de
13 posições separados por dois espaços e deixa Nosso Número vazio. A validação
estrita de versão é uma proteção nova do Python: o leitor Delphi não a faz.
O seu laço também omite J53 e pode despachá-lo como J principal; a engine o
trata exclusivamente como complemento físico.

## Verificação

- Os cinco wrappers leem suas formas e versões permitidas.
- J, J52, J53 e Z expõem seus campos posicionais; J99/B/C/D/5 seguem brutos.
- Cabeçalho de outro banco, versão/forma inválida, complemento órfão,
  sequencial inválido e contagens divergentes são rejeitados.
- Z, ocorrência `00` e grupos repetidos nunca marcam liquidação.
