# Retorno de concessionárias Inter — desenho técnico

## Objetivo

Ler retornos Inter de pagamentos de contas e tributos com código de barras no perfil `077/107/C/20/11/046`, expondo cada segmento O para conciliação do ERP.

## Contexto e limites

O adaptador Inter já gera O na remessa e lê retornos A/B, mas não interpreta o retorno das concessionárias. O manual Inter v1.21 define o retorno como `Header do lote → O* → Trailer do lote`, sem complemento. No O, o código de barras ocupa 18–61, concessionária 62–91, vencimento 92–99, pagamento 100–107, valor 108–122, Seu Número 123–142 e Nosso Número 143–162. O arquivo pode conter vários lotes desse perfil.

O retorno será disponibilizado para conciliação manual: `is_settled` ficará sempre `False`, inclusive quando a ocorrência for `00`. O Inter informa que o arquivo de retorno pode agrupar movimentos de um período, sem relação garantida de um para um com uma remessa; não é seguro automatizar baixa sem amostra homologada.

Ficam fora deste incremento: aceitar o serviço 22 como equivalente, processar A/B/J/N de outros tipos no mesmo leitor, interpretar a regra financeira dos códigos de ocorrência e homologar com arquivo real.

## Abordagens consideradas

1. Adaptar o leitor A/B: mistura contratos incompatíveis e aceitaria segmentos que não pertencem ao perfil O.
2. Duplicar a leitura do envelope 107/046: resolve o caso, mas multiplica regras de cabeçalho entre leitores Inter.
3. Extrair a leitura do envelope Inter e criar um leitor O exclusivo: preserva o contrato A/B atual, centraliza o envelope e rejeita estrutura indevida. Esta é a abordagem adotada.

## Contrato público

O pacote exportará `parse_inter_concession_return(content, production=False)`, `InterConcessionReturn`, `InterConcessionReturnBatch` e `InterConcessionReturnPayment`.

O pagamento exporá sequência, movimento, código de barras, concessionária, vencimento, pagamento, valor, Seu Número, Nosso Número, reserva crua, ocorrências separadas, ocorrências cruas e `is_settled=False`. Zeros à esquerda em referências e Nosso Número serão preservados. O argumento `production` será aceito por simetria com os demais leitores, sem habilitar baixa automática.

O leitor aceitará múltiplos lotes sequenciais somente quando todos forem `C/20/11/046`; O é o único detalhe admitido. Divergência de contagem, total monetário comparável, sequência, ocorrência `HA` de lote ou segmento inesperado interrompe a leitura com `ValueError`, sem retorno parcial. Se um detalhe de erro não trouxer valor monetário, ele permanece disponível para conferência manual; outras ocorrências de lote também permanecem disponíveis sem alterar a decisão manual dos detalhes.

## Reuso

Um helper interno do Inter concentrará a validação do arquivo 107, a origem e a data de geração, usado pelos leitores A/B e O. `read_concession_return_fields` continuará sendo a fonte única dos campos posicionais do segmento O.

## Verificação

Os testes cobrirão dois O, Nosso Número com zeros à esquerda, ocorrências `00`, `BD` e `02` no O normal (`000`), total e sequência inválidos, lote `HA`, segmento inesperado, múltiplos lotes e regressão do leitor A/B. A suíte completa permanece obrigatória.

## Fonte

Manual CNAB 240 Pagamentos Inter v1.21 (10/02/2026): composição de retorno, página 10; segmento O, página 28; trailer, página 29; ocorrências, página 30.
