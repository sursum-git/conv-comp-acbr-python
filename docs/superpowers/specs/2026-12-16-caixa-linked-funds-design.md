# Fundos vinculados Caixa — desenho

## Intenção

Permitir que remessas Caixa de arrecadação (`O`) e DARF (`N2`) declarem o
CPF/CNPJ do favorecido exigido para contas FUNDEB, FNDE e fundos municipais ou
estaduais de saúde. É uma extensão opt-in baseada no MO37270, não uma
compatibilidade atribuída ao ACBr.

## Escopo

Adicionar `CaixaLinkedFundsPayment(payment, beneficiary_tax_id)`, aceitando
somente `ConcessionPayment` e `DarfPayment`, em lote exclusivo de inclusão.
O serializador grava o documento nas posições 217--230 do O ou N2 e preserva
todo o restante do detalhe, total e envelope Caixa existentes.

`beneficiary_tax_id` aceita CPF de 11 ou CNPJ de 14 dígitos, ambos com dígitos
verificadores válidos. CPF é preenchido com três zeros à esquerda para ocupar
as 14 posições. Essa normalização segue o tratamento de CPF já usado no
projeto, mas o manual Caixa não especifica o preenchimento do CPF; portanto a
documentação deve exigir homologação antes de produção.

## Fora de escopo

- GPS/N1: a evidência pública oficial disponível não confirmou o campo.
- Crédito em conta A: contas vinculadas exigem motivo em A.178--217, não este
  CPF/CNPJ.
- Boleto J, Pix, FGTS e cancelamentos: o contrato específico do campo não foi
  comprovado para essas operações.
- Alterar `ConcessionPayment` ou `DarfPayment` genéricos, ou o comportamento
  de outros bancos.

## Decisão técnica

O wrapper fica em `models.py` e é exportado no pacote público. `caixa.py`
reconhece um lote exclusivo do wrapper, valida e normaliza o documento uma
única vez por pagamento, serializa o objeto interno pelo caminho Caixa atual e
substitui apenas `detail[216:230]`. Mistura de wrapper e pagamento normal, ou
de O e N2, continua inválida para manter um lote homogêneo.

## Alternativas consideradas

1. Adicionar o campo aos modelos genéricos: rejeitada, pois o requisito é
   exclusivo da Caixa e poluiria todos os bancos.
2. Cobrir A/J/GPS/cancelamento no mesmo incremento: rejeitada, pois cada um
   tem contrato próprio incompleto.
3. Wrapper Caixa opt-in para O/N2: escolhida, pois corresponde às posições
   oficiais verificadas e mantém a extensão auditável.

## Verificação

- CNPJ aparece exatamente em O/N2.217--230.
- CPF válido ocupa 14 posições com três zeros à esquerda.
- Documento inválido, tipo interno não suportado, lote misto e tentativa de
  cancelamento retornam diagnóstico, sem produzir arquivo parcial.
- Remessas Caixa existentes permanecem byte a byte inalteradas.
