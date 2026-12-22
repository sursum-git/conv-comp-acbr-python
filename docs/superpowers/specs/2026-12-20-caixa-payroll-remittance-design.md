# Remessa de folha Caixa — desenho

## Objetivo

Adicionar `CaixaPagForGenerator.generate_payroll(remittance)` para gerar
somente a inclusão de folha Caixa no envelope `104/080/C/30/01/041`.

## Contrato público

A rota recebe `PaymentRemittance` com `CaixaPayrollPayment`, que combina
`AccountPayment` e `PostalAddress` obrigatório para o Segmento B. Ela é
separada de `generate()`, que continua exclusiva do compromisso `01` de
fornecedores. A configuração existente
`CaixaPagForConfig` continua definindo parâmetro de transmissão e ambiente.

## Validação

- `Company.agreement_code` tem 12 dígitos no formato `CCCCCC TT NNNN` e aceita
  somente compromisso `02` ou `06` na rota de folha.
- Empresa e empregado usam banco Caixa `104`; cada crédito é interno, câmara
  `000`, sem TED, DOC, Pix, ISPB ou complemento exclusivo do BB.
- A conta do empregado deve ser a conta-salário habilitada no convênio. O
  modelo não consegue comprovar a natureza contratual da conta; o adaptador
  aceita somente conta corrente informada como ausente/`01`, nunca poupança.
- Há apenas `CaixaPayrollPayment`, em lote homogêneo, com referências
  numéricas, positivas e consecutivas de seis posições; o máximo é 49.999
  empregados, pois cada um ocupa A+B.
- Ambiente, NSA, data/hora, conta e empresa reutilizam as validações Caixa já
  existentes. Qualquer erro devolve diagnóstico sem conteúdo parcial.

## Serialização

O arquivo mantém header Caixa `104/080`, densidade `01600` e ambiente
`P`/`T`. O header de lote usa operação `C`, serviço `30`, forma `01`, versão
`041`, convênio completo e parâmetro de transmissão. Cada empregado gera A+B:

- A: movimento `000`, câmara `000`, banco favorecido `104`, referência de
  seis posições, conta tipo `1`, data e valor do `AccountPayment`.
- B: CPF/CNPJ e endereço obrigatório do empregado, com número zerado em cinco
  posições e CEP em 5+3, data de pagamento, valores complementares zerados e
  reserva final vazia.

O trailer totaliza somente A e conta A+B fisicamente. Não há cancelamento,
manutenção, retorno ou baixa automática nesta entrega.

## Evidências

- O manual MO37270 da Caixa define serviço `30`, forma `01`, versão `041`,
  compromisso `02` ou `06`, crédito em conta-salário Caixa e A+B obrigatório.
- O escritor Caixa atual do ACBr serializa convênio, compromisso, parâmetro,
  A/B e trailers no mesmo perfil estrutural; o Python atual fixa somente o
  compromisso `01`/serviço `20`.

Manual oficial: <https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf>
