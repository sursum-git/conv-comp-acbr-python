# Retorno de folha Caixa — desenho

## Objetivo

Adicionar `parse_caixa_payroll_return(content, production=False)` para ler o
retorno salarial Caixa no envelope `104/080/C/30/01/041`, com compromisso
`02` ou `06`.

## Contrato público

A função devolve o já público `CaixaAccountReturn`, seus lotes e pagamentos.
Os segmentos A, B e Z da folha usam os mesmos campos posicionais do retorno
de pagamentos em conta; não há novo dataclass nem alteração da API de
`parse_caixa_account_return()`, que continua exclusiva para fornecedor
`C/20` e compromisso `01`.

## Validação

- Arquivo: banco `104`, retorno `080`, direção `2`, densidade `01600`, NSA,
  empresa, conta de débito, parâmetro e trailers Caixa válidos.
- Lote: `C/30/01/041`, empresa, seis dígitos iniciais do convênio, parâmetro
  e conta iguais ao header de arquivo; compromisso somente `02` ou `06`.
- Cada empregado contém A seguido obrigatoriamente de B e Z opcional, em
  sequenciais físicos, com controles, quantidade e total do lote coerentes.
- `production=True` apenas preserva a intenção do chamador. Até uma amostra
  homologada confirmar ocorrências e liquidação de folha, todo pagamento fica
  com `is_settled=False`.

## Implementação

Um módulo novo reutiliza os dataclasses e os leitores posicionais de
`caixa_account_return.py`, mas aplica validadores próprios de serviço,
compromisso e grupos de folha. O parser fornecedor não é flexibilizado.

## Evidências

O leitor Caixa do ACBr herda o leitor CNAB 240 genérico, que lê A/B/Z sem
restringir o serviço. O manual MO37270 define a folha como serviço `30`,
forma `01`, versão `041` e compromissos `02`/`06`.

- [Manual Caixa MO37270](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf)
- [Leitor Caixa ACBr](https://raw.githubusercontent.com/frones/ACBr/master/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.LerTxtRetorno.pas)
- [Leitor CNAB 240 ACBr](https://raw.githubusercontent.com/frones/ACBr/master/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas)
