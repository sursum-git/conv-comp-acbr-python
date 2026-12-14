# Remessa atual de arrecadação Sicredi

## Intenção

Permitir gerar a inclusão Sicredi de contas e tributos com código de barras
no perfil atual `748/089/C/22/11/012`, para completar o fluxo que já possui
leitura de retorno O/Z e exclusão de O atual.

## Estado atual

`SicrediPagForGenerator` gera `ConcessionPayment`, mas reproduz o perfil
histórico do ACBr: arquivo `082`, lote `042` e convênio de 20 posições. O
pacote já lê retorno O/Z e reemite exclusões de O no perfil atual
`089/C/22/11/012`. Portanto, o que falta é somente a inclusão atual; não há
motivo para converter uma remessa legada já emitida.

## Desenho escolhido

A API pública receberá uma escolha explícita:

```python
SicrediPagForGenerator().generate(
    remittance,
    concession_layout="current_089_012",
)
```

`"legacy_082_042"` será o padrão e preservará integralmente a saída atual.
`"current_089_012"` aceitará apenas um lote homogêneo de
`ConcessionPayment`, com no máximo 10.000 itens. Ele não poderá ser combinado
com `historical_taxes=True`.

Como a própria biblioteca já lê e cancela O atual, a inclusão também validará
os campos que esses fluxos usam para identificar a origem: empresa, convênio,
agência, conta e nome precisam ser reconhecíveis; concessionária e referência
empresarial preenchida não podem começar por espaço ou ser somente zeros. A
referência vazia continua válida, pois o guia a declara opcional; ela apenas
não pode ser escolhida depois para exclusão.

A base compartilhada ganhará parâmetros internos para versão de lote, cauda
do header de lote e reservado do trailer, todos com os valores legados como
padrão. O perfil atual Sicredi reutilizará a serialização do segmento O, mas
sobrescreverá o convênio para quatro posições e restringirá o tipo de lote.
Assim, Unicred e a remessa Sicredi legada continuam byte a byte compatíveis.

## Layout confirmado

- Header de arquivo: versão `089`; convênio em 33–36 e espaços em 37–52.
- Header de lote: `C/22/11/012`; convênio no mesmo formato; `01` em 223–224
  conforme a crítica operacional AB e espaços em 225–230.
- Segmento O: inclusão `000`, código de barras em 18–61, concessionária em
  62–91, datas, valor, referência empresarial opcional em 123–142, Nosso
  Número vazio em 143–162 e reservados em branco.
- Trailer do lote: total em 24–41, zeros em 42–59 e espaços em 60–240.
- Arquivo: ASCII, 240 posições por registro e CRLF.

A tabela do guia descreve 223–230 como filler, mas a crítica AB torna `01`
obrigatório nas duas primeiras posições. A saída nova usará `01`; os leitores
e o cancelador continuam tolerando o filler em arquivos recebidos.

Fonte: [Guia CNAB 240 PagFor Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor).

## Fora de escopo

- Tornar o perfil atual o padrão ou converter arquivos `082/042` existentes.
- Aceitar A/B, J/J52, Pix, GPS, DARF ou DARJ no perfil atual de arrecadação.
- Alterar o parser O/Z ou o cancelamento O atual.
- Declarar homologação de produção sem uma remessa aceita e retorno do
  convênio real.

## Critérios de aceitação

- A opção atual gera `089/C/22/11/012`, convênio de quatro posições, O
  existente e trailer atual corretos.
- Uma saída gerada é aceita diretamente por `generate_cancellation()` para O.
- O modo padrão continua `082/042` com convênio/trailer legados.
- Mais de 10.000 itens, lote misto, convênio maior que quatro, modo histórico
  e opção desconhecida falham sem conteúdo parcial.
- Dados de origem ou detalhes O incompatíveis com o retorno/cancelamento atual
  são recusados já na inclusão, sem afetar o perfil legado.
- README e matriz de cobertura diferenciam os perfis e exigem homologação.
