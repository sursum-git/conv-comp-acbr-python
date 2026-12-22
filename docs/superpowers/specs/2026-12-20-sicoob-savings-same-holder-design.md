# Sicoob: poupanca e TED da mesma titularidade

## Objetivo

Completar duas formas de fornecedores que o leitor Sicoob ja reconhece e que
o guia oficial enumera: credito interno em poupanca (`05`) e TED externa da
mesma titularidade (`43`). A API publica continua sendo `AccountPayment`.

## Selecao da forma

- Um destino Sicoob (`756`), camara `000`, sem modalidade nem finalidade e
  `BankAccount.account_type="03"` gera forma `05`.
- Uma TED para banco externo, camara `018`, finalidade de cinco digitos e
  CPF/CNPJ do `Beneficiary` igual ao da `Company` gera forma `43`.
- Os caminhos existentes continuam como estao: conta corrente interna `01`,
  TED de fornecedor `41` e DOC historico `03`.

O comparador de titularidade usa a representacao CNAB normalizada de
CPF/CNPJ. Poupanca externa, tipo de conta convencional diferente de corrente
ou poupanca, conta de pagamento bruta e ISPB nao possuem contrato neste lote
e devem retornar diagnostico, sem arquivo parcial.

## Arquivo e lote

As duas novas rotas reutilizam A/B, contagem fisica, total e trailers ja
existentes, no envelope `756/087/C/20/<forma>/045`. Um lote nao pode misturar
formas diferentes, mesmo quando ambas usam `transfer_method=None` ou `TED`.

## Limites

Nao inclui DOC de mesma titularidade, manutencao, retorno novo, transmissao ou
homologacao. O retorno existente ja aceita `05` e `43`; esta entrega apenas
faz a remessa espelhar esse contrato.

## Evidencias

- Guia Sicoob Pagamentos e Transferencias v3.3, G029: formas `05`, `41` e
  `43`, e observacao sobre titularidade e camara.
- Fonte ACBr `PagFor.Sicoob.GravarTxtRemessa.pas`: inclui
  `flCreditoContaPoupanca` e `flTEDMesmaTitularidade` no lote `045`.
- `parse_sicoob_account_return`: ja valida `05` como credito interno e `43`
  como TED cujo documento do B coincide com o da empresa.
