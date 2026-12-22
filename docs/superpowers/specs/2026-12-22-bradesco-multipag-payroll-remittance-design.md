# Folha de pagamento Bradesco Multipag — desenho técnico

## Objetivo

Adicionar a geração local de inclusão de folha Bradesco Multipag por
`BradescoPagForGenerator.generate_payroll(remittance)`, sem reinterpretar ou
alterar a rota atual de fornecedores em `generate()`.

## Contrato público

A nova operação recebe uma `PaymentRemittance` exclusiva de `AccountPayment`.
Cada empregado deve ser um `Beneficiary`, com CPF numérico válido de onze
dígitos, conta corrente Bradesco (`237`, tipo ausente ou `"01"`) e câmara
`"000"`. Não serão criados modelos públicos específicos de empregado: os
dados já representados por `AccountPayment`, `Beneficiary` e `BankAccount`
são suficientes para a remessa.

O método dedicado é o limite de intenção. `generate()` continua emitindo
fornecedor no serviço 20; `generate_batches()` não aceita folha nesta entrega.

## Leiaute e serialização

O arquivo será `237/089`, com header Multipag existente e densidade `01600`.
O lote é exclusivamente `C/30/01/045`, com indicador de débito `01`. Cada
empregado gera os segmentos físicos A e B, nessa ordem:

- A usa movimento `000`, câmara `000`, banco destino `237`, conta do
  empregado, referência e valor do `AccountPayment`;
- B grava tipo de inscrição `1` e CPF completado a quatorze posições;
- os campos complementares do B convencional permanecem vazios/zerados como
  no escritor Delphi do ACBr para crédito interno convencional; em especial,
  B.233--240 fica em branco.

Os helpers Bradesco existentes (`_company_fields`, `_segments`,
`_bradesco_payment_header`, `_bradesco_payment_batch` e
`_finish_transfer_file`) serão reutilizados. Com N empregados, há 2N detalhes;
os trailers contam os detalhes físicos e somam somente os valores dos A.

## Validações e limites

- a remessa deve ter `test_mode=False`, sequência de 1 a 999999, data/hora
  válida e uma tupla não vazia de até 49.999 empregados;
- cada item é diretamente um `AccountPayment`, sem Pix, retenções, segmento 5,
  instruções ou outros wrappers;
- empregado é `Beneficiary` com CPF de exatamente onze dígitos e verificadores
  válidos; CNPJ não é aceito;
- conta de destino é `BankAccount` Bradesco, com agência e conta numéricas não
  zeradas, dígitos válidos, e tipo `None` ou `"01"`;
- TED, DOC, finalidade de transferência, ISPB, conta de pagamento,
  `payment_account_number`, complemento B exclusivo do BB e câmara diferente
  de `"000"` são rejeitados;
- a validação é atômica: erro no segundo empregado não devolve conteúdo.

## Compatibilidade e fora de escopo

As saídas existentes de Bradesco (fornecedor, poupança, TED, Pix, boleto,
arrecadação, tributos, OP, retenções, segmento 5, manutenção e multilote)
permanecem inalteradas. Não fazem parte desta entrega retorno, baixa,
cancelamento, manutenção, folha SIAPE, cartão-salário, mistura de serviços ou
homologação bancária real.

A implementação produz arquivo estruturalmente compatível com o writer ACBr e
com o manual Multipag, mas a aceitação depende do convênio de folha e de
homologação Bradesco.

## Evidências

- Manual Multipag Bradesco v08, serviço 30, forma 01 e registros A/B:
  <https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf#page=23>
- Conversão ACBr de pagamento salarial:
  <https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L729-L748>
- Writer Bradesco do ACBr:
  <https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L67-L230>
