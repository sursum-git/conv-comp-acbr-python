# Folha salarial convencional Itaú SISPAG — desenho

## Objetivo

Adicionar a folha salarial convencional Itaú como lote exclusivo
`341/C/30/01/040`, sem confundi-la com pagamentos de fornecedores
`C/20/01/040` ou com o Cartão Salário Itaú `C/30/60/040` já existente.

## API

`ItauPayrollPayment(payment: AccountPayment)` será uma dataclass imutável e
pública. O pagamento interno deve ter um `Beneficiary` com conta-corrente
Itaú (`341`), câmara `000`, sem TED, DOC, ISPB, conta de pagamento ou
complemento convencional do BB. `BankAccount.account_type` pode ser omitido
ou ser `"01"`; poupança e conta de pagamento não pertencem à folha
convencional.

A forma é sempre `01`, mesmo quando o CPF/CNPJ do empregado coincidir com o
da empresa: a API não deve transformar uma folha contratada como `30/01` em
uma forma de fornecedor de mesma titularidade. Se a classificação comum não
resultar em `01`, a remessa falha.

## Serialização e compatibilidade

Cada empregado gera somente o segmento A convencional. O lote usa serviço
`30`, forma `01`, versão `040`, e o trailer salarial que o writer atual do
ACBr usa para qualquer `tsPagamentoSalarios`: valor financeiro seguido de
três acumuladores zerados, todos com 14 posições. A/B/C, D/E/F, holerite e
histórico variável não são emitidos.

O perfil base também deixa A.218--219 (situação do empregado) em branco: a
API não inventa um cadastro contratual de situação funcional sem mapeamento
completo no ACBr e no convênio.

Este é deliberadamente um perfil de compatibilidade ACBr. O manual SISPAG
v086.2 atual descreve para crédito em conta-corrente um trailer comum com
quantidade de seis posições, total de 18 e dois acumuladores de 18; por isso
o lote `30/01` precisa de homologação Itaú antes de transmissão em produção.
O arquivo continua na versão ACBr `081`, embora o manual público cite `080`.

O wrapper de folha e `ItauSalaryCardPayment` pertencem a grupos exclusivos:
não podem ser misturados entre si ou com fornecedores. O multilote existente
continua a reunir lotes válidos sem alteração estrutural.

## Fora do escopo

- demonstrativo por web/e-mail (B/C), holerite (D/E/F) e histórico variável
  (`1707`/`HPxx`);
- manutenção `517`/`519`/`999` de folha, pois `payment_form="01"` atual
  representa somente A de fornecedor no serviço `20`;
- leitor/baixa de retorno salarial `C/30`, transmissão e homologação.

## Evidências

- O manual SISPAG v086.2 define o serviço `30` como salários, a forma `01`
  como crédito em conta-corrente Itaú e a `60` como Cartão Salário; para
  salários exige exclusivamente TEF e rejeita DOC, TED, OP e cheque.
- O conversor ACBr mapeia `tsPagamentoSalarios` para `30`,
  `flCreditoContaCorrente` para `01` e `flCartaoSalarioItau` para `60`.
- O writer Itaú ACBr grava A convencional e, para qualquer serviço salarial,
  usa o trailer especial de quatro campos de 14 posições.

Manual oficial: <https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf>

Fontes ACBr: <https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas> · <https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas>
