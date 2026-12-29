# Forma de pagamento P014 no Sicoob

O parâmetro opcional `payment_indicator` seleciona a forma de débito no cabeçalho de lote: `"01"` para conta corrente, `"02"` para empréstimo ou financiamento e `"03"` para cartão de crédito. A opção está disponível em `SicoobPagForGenerator.generate` e `generate_payroll`. Sem ela, o gerador mantém o preenchimento anterior de cada modalidade; nos lotes que oferecem P014, o padrão é `01`.

```python
resultado = SicoobPagForGenerator().generate(remessa, payment_indicator="02")
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Em `generate_batches`, informe `payment_indicators=("02", None, "03")` com uma entrada por lote; `None` preserva o valor padrão. As formas de boleto e Pix QR `30`, `31` e `47` reservam essas posições e rejeitam a opção, inclusive `"01"`. As demais opções de lote continuam disponíveis. Todos os lotes são validados antes de gerar o arquivo.

Os retornos especializados e mistos de conta, folha, arrecadação e tributos N1–N3/N8 preservam o campo em `batch.payment_indicator`. Para guias de compatibilidade N4–N7, o cabeçalho completo está em `batch.raw_header`, e P014 ocupa `raw_header[222:224]`. Retornos com `02` ou `03` permanecem para conferência, sem baixa automática. A regra também vale quando o retorno é lido pelo parser misto.

O [guia oficial de pagamentos e transferências](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=49) descreve P014 nas posições 223–224 para transferências e tributos; o [guia de folha](https://www.sicoob.com.br/documents/20128/1635942/Folha_Pagamento_CNAB_240.pdf/a4fd337e-6004-1cc3-f848-03f1727e82f2?download=true&t=1747666718558&version=1.0#page=25) também o prevê. O [writer ACBr Sicoob](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas) grava o indicador nos lotes que não são de boleto convencional. O manual exige acordo com o banco: informar `02` ou `03` não comprova que o convênio permita a modalidade nem substitui requisitos contratuais. Homologue cada operação e confirme o retorno com a cooperativa. As guias adicionais de compatibilidade ACBr, incluindo DARJ, também precisam de confirmação específica.
