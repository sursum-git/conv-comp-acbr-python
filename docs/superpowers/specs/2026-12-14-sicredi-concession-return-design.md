# Retorno de arrecadação O/Z Sicredi

## Intenção

Adicionar ao pacote Python a leitura do retorno Sicredi de contas e tributos
com código de barras. O ERP receberá os campos do segmento O e o comprovante
Z já estruturados, sem precisar repetir o leiaute CNAB 240.

## Estado atual

`SicrediPagForGenerator` já gera a remessa de `ConcessionPayment`, mas no
perfil histórico do ACBr (`082/042`). O pacote já lê os retornos Sicredi de
conta, boleto e tributos pelo perfil atual `089`; não há leitor público para
o segmento O. Os campos físicos de O são compartilhados com outros bancos em
`read_concession_return_fields()`.

## Abordagens consideradas

1. Preservar somente linhas brutas: não oferece um contrato útil ao ERP.
2. Generalizar todos os leitores de arrecadação: aumentaria o risco de
   misturar envelopes, controles e regras de conciliação distintos.
3. Criar adaptador Sicredi pequeno, reutilizando os campos comuns e a leitura
   de arquivo Sicredi: escolhida. Mantém o comportamento bancário isolado e
   evita repetir offsets CNAB.

## Desenho escolhido

Será criado `sicredi_concession_return.py`, com
`parse_sicredi_concession_return()` e dataclasses públicas de arquivo, lote e
pagamento. O parser reutiliza `_read_sicredi_return()` para o arquivo `748/089`
e `read_concession_return_fields()` para O. `SicrediReturnAuthentication`
continua sendo o tipo público do comprovante Z.

O leitor aceita o lote atual `C/22/11/012` e grupos físicos `O -> Z?`.
Z pode faltar para que um retorno incompleto ainda seja disponível para
conferência, mas nunca habilita baixa. W e qualquer outro complemento não
documentado para esse perfil são rejeitados, evitando associação ambígua.
Os campos de ocorrência brutos de O, Z, header e trailer serão preservados
quando necessários para explicar por que uma entrada ficou manual.

## Baixa automática

`is_settled=True` será deliberadamente restrito a retorno de produção cujo
arquivo, lote, sequência física e totais estejam coerentes. O deve ter
movimento `000`, ocorrência canônica isolada `00`, nome de concessionária e
referência da empresa identificáveis, documento bancário vazio, datas válidas
entre 1994 e a data de geração, valor positivo e código de barras de
arrecadação válido/coerente com o valor. Z deve ser subsequente, com
autenticação e protocolo identificáveis, ocorrências vazias ou canônicas e
reservado em branco.

Mesmo que o manual permita referência da empresa vazia, ela será exigida para
baixa automática: sem Nosso Número, uma referência vazia não é identidade
suficiente para o ERP. O item continuará legível para conciliação manual.
Referências da empresa, códigos de barras, autenticações ou protocolos
repetidos removem a baixa dos itens envolvidos.

## Layout confirmado

O guia atual do Sicredi determina O obrigatório para `C/22/11`, com código
de barras em 18–61, concessionária em 62–91, vencimento em 92–99, pagamento
em 100–107, valor em 108–122, referência da empresa em 123–142, documento
do banco em 143–162 e reservado em 163–230. Z devolve autenticação em 15–78,
protocolo em 79–103 e ocorrências em 231–240. O guia declara O/Z no retorno
e registra que `00` confirma o pagamento. O perfil adotado é `748/089` e
`C/22/11/012`, igual aos demais retornos atuais Sicredi; `082/042` gerado
pelo ACBr permanece legado e é recusado pelo leitor.

Fonte: [CNAB 240 PagFor Sicredi, seções 4.3–4.4, 5.8, 5.13–5.14 e G099](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor).

## Fora de escopo

- Alterar a remessa Sicredi histórica `082/042` ou seu cancelamento.
- Aceitar/interpreter segmentos W ou FGTS nesse retorno.
- Inferir baixa quando a referência empresarial estiver vazia.
- Prometer homologação bancária; ela exige retorno real anonimizado do
  convênio.

## Critérios de aceitação

- O/Z `748/089/C/22/11/012` expõe todos os campos e o comprovante.
- Produção confirmada, valores e controles coerentes permite baixa.
- Falta de Z, dado reservado, ocorrência deslocada, identidade repetida,
  total divergente ou dados de código de barras inválidos mantém conferência.
- A ordem/grupo físico e os envelopes legados ou incompatíveis são rejeitados.
- A API é exportada, documentada e coberta por testes posicionais.
