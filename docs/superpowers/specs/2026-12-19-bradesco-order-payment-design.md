# Ordem de Pagamento Bradesco — desenho

## Objetivo

Adicionar a inclusão de Ordem de Pagamento (OP) à disposição do favorecido no
Multipag Bradesco, sem transformar uma conta bancária fictícia em requisito da
API pública.

## Evidência e escopo

O manual público Multipag Bradesco versão 08, revisado em julho de 2025,
descreve a forma de lançamento `10`, o lote `C/20/10/045` e os segmentos A e
B. A versão corrente do ACBr também converte `flOPDisposicao` para a forma
`10`.

A entrega cobre inclusão de OP em lote homogêneo, com A/B, arquivo `089`,
totais e sequenciamento CNAB existentes. O retorno de forma `10` é lido
estruturalmente em A/B/C/5/Z apenas para conciliação, sempre com
`is_settled=False`. Baixa automática, cancelamento e manutenção ficam fora do
escopo até haver uma amostra homologada pelo convênio.

## API

`BradescoOrderPayment` será uma dataclass imutável e pública. Ela receberá o
favorecido identificado, os campos contratuais A de câmara e conta de destino
(`BankAccount`), e os dados de pagamento e do segmento B que o leiaute exige.
O writer atual do ACBr grava esses campos exatamente como o chamador os
informa; o manual não define um default específico para OP. A classe não
reutiliza `AccountPayment`: OP não representa crédito em uma conta do
favorecido, mesmo quando o convênio exige valores técnicos nas posições de
conta do segmento A.

## Implementação

O gerador terá um caminho exclusivo para um lote de OP. Esse caminho reutiliza
as primitivas CNAB comuns para empresa, registro, datas, valores, identificação,
trailer e totalização; apenas A/B específicos da OP serão novos. O caminho
existente de conta, TED, DOC e Pix não será alterado. Lotes mistos falham antes
de devolver conteúdo.

## Segurança do contrato

- CPF/CNPJ e campos numéricos serão validados antes da serialização.
- Câmara, banco, agência, conta e DVs serão validados e serializados como
  dados contratuais explícitos, sem criar defaults de OP.
- `AccountPayment(transfer_method="OP")` continuará inválido no Bradesco.
- Os testes verificarão offsets, 240 bytes, sequências físicas, trailers,
  isolamento do lote e falha atômica.
- Os testes de retorno verificarão `00`, `5I` e `5J` sem baixa automática.
