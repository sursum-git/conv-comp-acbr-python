# Retorno de arrecadação base ACBr — desenho

## Intenção

Converter a leitura CNAB-240 de arrecadação do leitor-base do ACBr para
CECRED/Ailos, Cresol, HSBC legado, Safra e Unicred Cooperativa. O resultado
é uma única API de conferência de grupos `O → W/5/Z`, sem declarar aceite
bancário, conciliação produtiva ou baixa automática.

## Escopo

Expor cinco funções públicas que recebem `content: bytes` e retornam a mesma
estrutura comum:

- `parse_cecred_concession_return`
- `parse_cresol_concession_return`
- `parse_hsbc_concession_return`
- `parse_safra_concession_return`
- `parse_unicred_concession_return`

Cada wrapper aceita exclusivamente retorno CNAB-240 tipo `2`, com os
perfis comprovados pelos escritores e leitores herdados do ACBr:

| Banco | Arquivo | Lote aceito |
| --- | --- | --- |
| CECRED/Ailos | `085/088` | `C/22/11/045` |
| Cresol | `133/087` | `C/22/11/012` |
| HSBC legado | `269/020` | `C/20/13/020` |
| Safra | `422/103` | `C/22/11/000` |
| Unicred Cooperativa | `136/103` | `C/20/11/042` |

O abre um grupo físico. Após ele, `W`, `5` e `Z` são aceitos em sua ordem
física e podem se repetir; todos preservam sequência, ocorrências e campos
brutos. `Z` também expõe autenticação e referência. Não há inferência de
semântica para W ou 5. O resultado preserva o O e os trailers, valida
linhas de 240 posições, banco, versões, sequência, contagens de lote e de
arquivo, e aceita um Ctrl-Z terminal.

O HSBC usa decoder próprio porque seu escritor reserva 19 posições para
Nosso Número e grava o indicador `N` na posição seguinte. O valor `N` fica
preservado em `raw_reserved`, em vez de contaminar `our_number`.

Todo `AcbrConcessionReturnPayment` terá `is_settled=False`, inclusive com
ocorrência `00` ou Z. A API não aceita argumento `production`.

## Fora de escopo

- perfis de arrecadação arbitrários aceitos pelos geradores de compatibilidade;
- Unimed Lavras `103/C/20|22/11/046`, Pix, conta em A/B, boleto J/J52 ou
  tributos N;
- interpretação fiscal de W19/FGTS, segmento 5, baixa, manutenção e
  homologação;
- garantia de que um convênio bancário entregue esses arquivos em produção.

## Abordagens consideradas

1. Duplicar cinco leitores: descartada, porque os leitores CECRED, Cresol,
   HSBC e Safra herdam integralmente `TArquivoR_CNAB240`, e a Unicred só
   sobrescreve A/B/G/H.
2. Uma engine com perfis estritos: escolhida. Compartilha O/W/5/Z e limita
   cada função ao envelope que as fontes do ACBr comprovam.
3. Aceitar todo serviço/forma que o gerador emite: descartada. A geração
   permite compatibilidade posicional, mas isso não prova um retorno bancário
   correspondente.

## Evidência

`CNAB240.LerTxtRetorno.pas` lê O, W e Z na base, com complementos `W/5/Z`
associados ao O precedente. Os leitores CECRED, Cresol, HSBC e Safra não
sobrescrevem esse caminho; a Unicred sobrescreve somente A/B/G/H. Os
escritores e testes atuais confirmam os cinco envelopes desta tabela. O
escritor O do HSBC grava `NossoNumero` com 19 posições e um indicador `N`.

## Verificação

- Os cinco wrappers leem apenas seu perfil e expõem O normalizado.
- W, 5 e Z repetidos permanecem associados ao O físico correto; Z é
  normalizado e também preservado bruto.
- O indicador HSBC não entra em `our_number`.
- Banco/arquivo/lote errado, complemento órfão, sequência inválida e
  contagens divergentes são rejeitados.
- `00`, Z e Ctrl-Z terminal nunca liquidam pagamentos.
