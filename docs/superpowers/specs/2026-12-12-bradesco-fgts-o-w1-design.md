# FGTS Bradesco O + W1 — desenho

## Objetivo

Permitir que `BradescoPagForGenerator` gere remessas Multipag CNAB 240 para
guias FGTS que exigem o segmento de arrecadação `O` seguido do complemento
`W1`, sem alterar o comportamento já publicado de FGTS no Itaú.

## Evidências e limites

- O provedor Bradesco do ACBr herda a gravação genérica de O/W; não há
  sobrescrita específica no banco. O escritor genérico posiciona O e W1 em
  [CNAB240.GravarTxtRemessa.pas](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L1020).
- O Multipag v6 identifica FGTS de arrecadação com O+W, serviço `22`, forma
  `11`, versão `012` e indicador de débito `01`. Os convênios/receitas
  documentados são 0181: `418` (recursal) e `604` (filantrópico), e 0182:
  `327`, `337`, `345` (parcelamento sem multa). [Manual Multipag,
  arrecadação e W](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=32)
- `Company.agreement_code` é o acordo da empresa com o banco; não representa
  o convênio de arrecadação FGTS. O gerador não tentará deduzir esse convênio
  a partir do código de barras.
- Esta entrega é apenas de remessa de inclusão. Não adiciona manutenção,
  baixa automática nem leitura de retorno W/FGTS.

## Interface pública

`FGTSPayment` ganha ao final da dataclass, preservando todos os construtores
posicionais existentes:

```python
due_date: date | None = None
concessionaire_name: str = "CAIXA ECONOMICA FEDERAL"
```

`due_date` é obrigatório somente no caminho Bradesco porque o segmento O o
exige. `contributor_name` continua reservado ao layout N9 do Itaú;
`concessionaire_name` identifica o arrecadador do O e pode ser substituído
pelo chamador se o convênio homologado exigir outro texto.

## Serialização

Para cada `FGTSPayment`, o Bradesco gera dois detalhes físicos consecutivos:

1. **O**: reutiliza o serializador compartilhado de `ConcessionPayment`, com
   o código de barras de 44 dígitos iniciado por `8`, o arrecadador, as datas,
   valor, referência e Nosso Número da guia.
2. **W1**: usa banco `237`, lote `0001`, tipo de registro `3`, sequencial
   físico próprio, segmento `W`, identificador `1`, uso da informação `9`,
   160 espaços, tributo `01`, receita em seis posições, tipo/número do
   contribuinte, identificador FGTS, lacre, dígito e 13 espaços finais.

A receita usa quatro dígitos normalizados e dois espaços finais, de modo que
`"418"` se torne `"0418  "`, igual a `FormatFloat('0000')` seguido de campo
texto do ACBr. CNPJ é gravado como tipo `01` e 14 dígitos; CEI, como tipo
`04`, 12 dígitos completados à esquerda até 14. `fgts_identifier`,
`seal_number` e `seal_digit` são identificadores ASCII imprimíveis, alinhados
à esquerda, de 16, 9 e 2 posições respectivamente.

O W1 recebe sequencial físico e conta nos trailers. O valor entra no total
financeiro apenas uma vez, pelo O. Portanto uma guia gera quatro registros de
lote (cabeçalho, O, W1 e trailer) e um arquivo de seis registros. O limite é
49.999 guias por lote, pois 50.000 guias exigiriam 100.000 sequenciais de
detalhe.

## Validações

- Aceitar exclusivamente as receitas normalizadas `0418`, `0604`, `0327`,
  `0337` e `0345`.
- Exigir `contributor_type` `CNPJ` ou `CEI`, com exatamente 14 ou 12 dígitos,
  respectivamente.
- Reaproveitar as validações de O para código de barras, vencimento, valor,
  referências, Nosso Número e nome do arrecadador.
- Exigir identificador FGTS, lacre e dígito nos comprimentos W1.
- Exigir lote homogêneo de `FGTSPayment`; misturas com conta, Pix, boleto,
  concessionária ou tributo falham de forma atômica com a referência da guia
  que causou o erro.
- `BradescoScheduleInstruction(FGTSPayment, ...)` permanece rejeitado.

## Reaproveitamento

Criar `src/pagfor/_cnab240_fgts.py` para o W1 comum de 240 posições. Ele não
conhece receitas nem banco contratual: recebe a guia, sequência e banco. A
regra dos cinco códigos pertence ao adaptador Bradesco. O O continua no
serializador compartilhado `_concession_segment`; nenhuma regressão deve ser
introduzida nos bancos que já o usam.

## Verificação necessária

Os testes posicionais devem comprovar CNPJ e CEI, campos e espaços de O/W1,
sequenciais, trailers e total não duplicado. Devem cobrir receitas, dados e
misturas inválidas, limite de 49.999, rejeição de manutenção e a regressão do
FGTS já suportado pelo Itaú. A documentação deve deixar explícita a
homologação obrigatória e a ausência de retorno/manutenção.
