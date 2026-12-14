# Captura DDA Itaú — desenho técnico

## Objetivo

Ler o retorno Itaú de Débito Direto Autorizado no arquivo `341/084`, lote
`I/03/022`, expondo os segmentos obrigatórios `G` e `H` para conferência. A
leitura não cria pagamento, não agenda título e nunca produz baixa automática.

## Contexto

O SISPAG existente lê retornos financeiros (`C/20` e `C/22`) nas versões
`080`/`081`. O DDA é um produto informativo diferente: usa versão de arquivo
`084`, operação `I`, serviço `03` e versão de lote `022`. Seus títulos podem
ser emitidos por qualquer banco contra a empresa cadastrada como sacado
eletrônico, portanto um movimento como `02` é evento do título, não quitação
de uma conta a pagar do ERP.

O manual oficial disponível é de janeiro de 2012, embora ainda esteja hospedado
pelo Itaú. O leitor será limitado ao leiaute publicado e documentará a
necessidade de confirmar a versão contratada com uma amostra atual anonimizada.

Fonte: [DDA Itaú — layout CNAB 240](https://download.itau.com.br/bankline/varredura_dda_itau.pdf).

## Decisão

Criar `itau_dda_return.py`, com a API pública:

```python
parse_itau_dda_return(content: bytes) -> ItauDdaReturn
```

O resultado preservará:

- metadados do arquivo, lote e inscrição da empresa;
- os campos de `G`, inclusive código de barras, cedente, datas, moeda,
  condições de cobrança e código de juros em `G.240`;
- o complemento obrigatório `H`, com sacador/avalista, descontos, multa,
  abatimento e as duas instruções;
- totais de valores e quantidade de moeda do trailer;
- linhas físicas originais de cada título.

O parser reutilizará a leitura física CNAB 240, contagens, agrupamento e a
conversão de valores. A regra comum das sentinelas DDA `11111111` e `99999999`
será movida para o núcleo CNAB e reaproveitada pelos leitores Santander,
Bradesco e Itaú. Os tipos públicos continuam próprios: o `H` do Itaú contém
instruções, ao contrário de Nosso Número/Reserva no Bradesco ou `Y53` no
Santander.

## Validações

- arquivo `341`, retorno, versão `084`, registros de 240 bytes e trailer de
  arquivo coerente;
- lote `I/03/022`, inclusive zeros em 12–13, preenchimentos reservados e
  trailer sem ocorrências;
- detalhes contínuos agrupados estritamente como `G/H`, com o mesmo movimento;
- campo `G.240` lido como código de juros, nunca como filler;
- totais de valor nominal e quantidade de moeda coerentes.

Títulos repetidos e seus movimentos continuam disponíveis. Não haverá parâmetro
`production`, `is_settled`, deduplicação ou alterações de estado.

## Fora de escopo

- envio, pagamento, agendamento ou baixa de títulos DDA;
- segmentos Y não descritos no manual DDA publicado;
- reutilizar J53 de pagamento de boleto como captura DDA;
- suporte a versões diferentes de `084/022` sem manual ou arquivo homologado;
- homologação: exige adesão ao DDA Itaú e retorno real anonimizado.
