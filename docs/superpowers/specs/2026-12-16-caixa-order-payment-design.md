# PagFor Caixa — Ordem de Pagamento CNAB 240

## Objetivo

Adicionar à Caixa a inclusão de Ordem de Pagamento (OP) à disposição no
perfil oficial `104/080/C/20/10/041`, sem modificar as formas já publicadas
de pagamento em conta, TED ou DOC.

## Evidência e fronteira

O Manual Operacional Caixa 37.270 v036 micro define a forma de lançamento
`10` como OP à disposição na tabela G029. O lote é de fornecedor (`C/20`),
o registro A usa câmara `700` para DOC e OP, e o registro B é obrigatório.
Para a forma `10`, B.23 (211--225, `X(015)`) deve receber o número do
favorecido; nas demais formas esse campo fica em branco.

Fonte: [MO37270 v036 micro, G029](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=41), [A](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=17) e [B.23](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=20).

O manual só lista A.18 (`0`, `1`, `2`) como “Tipo de conta — Finalidade
TED”; ele não fixa um valor para OP. Também não prescreve valores de
banco/agência/conta de destino quando a OP não representa crédito em conta.
Logo, o adaptador não atribui defaults nem zera esses campos: o chamador
informa explicitamente os dados do seu convênio e o tipo de conta de A.18.
A aceitação bancária continua dependente de remessa e retorno reais do
convênio.

## API

Criar em `pagfor.models` e exportar em `pagfor`:

```python
@dataclass(frozen=True, slots=True)
class CaixaOrderPayment:
    payment: AccountPayment
    beneficiary_document: str
    destination_account_type: str
```

O campo `payment` deve ser um `AccountPayment` com
`transfer_method="OP"`, `clearing_house_code="700"`,
`transfer_code=None` e `ispb=None`. `beneficiary_document` ocupa B.23 e é
um identificador ASCII imprimível não vazio de até 15 posições.
`destination_account_type` é obrigatório e aceita exatamente `"0"`, `"1"`
ou `"2"`; o chamador escolhe a convenção aplicável ao seu contrato. A conta
de destino continua no `Beneficiary.bank_account` interno e é serializada
sem suposições adicionais.

O wrapper é aceito somente em lote homogêneo de inclusão por
`CaixaPagForGenerator.generate`. `generate_account_cancellation`, retornos,
baixa automática, manutenção e homologação não fazem parte deste incremento.
Um `AccountPayment(transfer_method="OP")` sem wrapper continua rejeitado
para não emitir B.23 vazio.

## Serialização

- Header: arquivo Caixa `080`, ambiente e convênio já validados pelo
  gerador.
- Header de lote: operação `C`, serviço `20`, forma `10`, versão `041`.
- Cada wrapper produz A seguido de B, ambos com sequência física crescente.
- A usa movimento `000`, câmara `700`, dados bancários informados pelo
  chamador, documento empresarial numérico de seis posições, tipo de conta
  explícito, data, `BRL` e valor. Campos específicos de DOC/TED permanecem
  em branco.
- B preserva CPF/CNPJ, data e zeros previstos pelo perfil existente, grava
  `beneficiary_document` alinhado à esquerda em 211--225 e deixa 226--240
  em branco.
- O trailer conta os dois registros físicos por OP e soma cada valor uma
  única vez.

## Rejeições e compatibilidade

Rejeitar sem conteúdo parcial: lote misto, wrapper malformado, método
diferente de OP, câmara diferente de `700`, finalidade DOC, ISPB,
`beneficiary_document` vazio/não ASCII/maior que 15, tipo A.18 fora de
`0/1/2`, referência não numérica/positiva/consecutiva e dados bancários
inválidos segundo as regras Caixa existentes.

O caminho atual `AccountPayment` nas formas `01`, `03` e `41` deve manter
os mesmos bytes, inclusive B.23 em branco. A forma `10` não promete
cancelamento nem interpretação de retorno até existir evidência bancária
aceita.
