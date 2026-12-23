# Retorno DARJ N8 — desenho

## Intenção

Ler o retorno CNAB 240 de DARJ (segmento N8) emitido pelos perfis de
compatibilidade ACBr do Bradesco, Santander e Sicoob. A API serve para
conferência e conciliação humana: nenhum N8 poderá marcar baixa automática,
inclusive quando `production=True`.

## Escopo

As funções existentes passam a aceitar somente estes envelopes adicionais:

| Parser | Arquivo/lote |
| --- | --- |
| `parse_bradesco_tax_return` | `237/089/C/22/21/040`, indicador de débito em branco |
| `parse_santander_tax_return` | `033/060/C/22/21/030`, indicador de débito em branco |
| `parse_sicoob_tax_return` | `756/087/C/22/21/012`, indicador de débito `01` |

Cada pagamento N8 continuará expondo os campos comuns de seu parser e terá o
novo campo opcional `darj: DarjReturnGuide | None`. N1--N7 permanecem sem
`darj`. O objeto compartilhado traz receita, tipo/número de inscrição,
inscrição estadual, documento de origem, principal, atualização monetária,
mora, multa, vencimento e período/parcela.

Os complementos B, W e Z são preservados pelas estruturas já públicas de
cada banco. No Sicoob, B passa a ser preservado em `raw_b_complement`; W e Z
continuam nos campos já existentes. A ausência de Z não invalida a leitura.

## Mapeamento N8

O leitor segue o escritor atual do ACBr, em posições CNAB de 1 a 240:

| Campo | Posições | Slice Python |
| --- | --- | --- |
| Receita | 111--116 | `[110:116]` |
| Tipo de inscrição | 117--118 | `[116:118]` |
| Inscrição do contribuinte | 119--132 | `[118:132]` |
| Inscrição estadual/município/declaração | 133--140 | `[132:140]` |
| Documento de origem | 141--156 | `[140:156]` |
| Principal | 157--171 | `[156:171]` |
| Atualização monetária | 172--186 | `[171:186]` |
| Mora | 187--201 | `[186:201]` |
| Multa | 202--216 | `[201:216]` |
| Vencimento | 217--224 | `[216:224]` |
| Período/parcela | 225--230 | `[224:230]` |
| Ocorrências | 231--240 | `[230:240]` |

`period_or_installment` fica como texto bruto de seis posições: ele pode ser
competência `MMAAAA` ou número de parcela, portanto o leitor não o converte
para data nem inventa um significado.

## Decisões

- O decoder N8 ficará em `_darj_return.py`, separado do writer
  `_cnab240_darj.py`, para compartilhar sem misturar semântica de remessa e
  retorno.
- Campos numéricos ou datas inválidos são preservados e expostos como
  `None`, como nos leitores tributários existentes; o arquivo continua útil
  para conferência. Envelope, lote, versão, contagem e sequência física
  continuam obrigatórios.
- A forma 21 não será adicionada ao leitor federal genérico nem a outros
  bancos: cada perfil acima é uma autorização explícita.
- A estrutura seguirá o layout gravado pelo writer ACBr. O leitor Delphi
  atual é inconsistente para N8 e não será copiado.

## Fora de escopo

- Homologação, transmissão, aceite bancário ou uma amostra real de retorno.
- Baixa, conciliação automática, manutenção ou cancelamento DARJ.
- Ampliação do N8 para outros bancos.
- Corrigir ou reproduzir as leituras inconsistentes de N8 no Delphi ACBr.

## Evidência

`CNAB240.GravarTxtRemessa.pas` do ACBr HEAD `2784a56` grava o N8 nas
posições acima. Os writers e testes do projeto confirmam os envelopes
Bradesco `089/C/22/21/040`, Santander `060/C/22/21/030` e Sicoob
`087/C/22/21/012`. O leitor-base ACBr tenta B/W/Z após N8, mas sua decodificação
interna de N8 diverge do writer; por isso esta conversão usa o layout de
remessa verificável e deixa o resultado em conferência.

## Verificação

- Uma matriz sintética dos três envelopes expõe todos os campos N8 e mantém
  `is_settled=False` em produção, inclusive com Z válido.
- B, W e Z ficam acessíveis nas estruturas públicas suportadas por cada
  banco; N8 sem Z continua legível.
- Versão, indicador de débito específico, forma, sequência física,
  complementos inválidos e totais/contagens inconsistentes são recusados ou
  mantidos fora de baixa segundo o controle já usado pelo parser.
- As regressões dos três leitores tributários e a suíte completa passam.
