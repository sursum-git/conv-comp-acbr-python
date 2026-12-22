# Retorno de folha Bradesco Multipag — desenho técnico

## Objetivo

Ler, exclusivamente para conferência, o retorno Multipag Bradesco de folha
`237/089/C/30/01/045` emitido para a remessa salarial já suportada.

## API e reutilização

Será exposta `parse_bradesco_payroll_return(content, *, production=False)`.
Ela devolve as dataclasses públicas já usadas no retorno em conta:
`BradescoAccountReturn`, `BradescoAccountReturnBatch` e
`BradescoAccountReturnPayment`. Não haverá modelos duplicados nem alteração no
contrato de `parse_bradesco_account_return`, que continua exclusivo de `C/20`.

O parser reutiliza o envelope Multipag 089, leitura de valores/datas,
agregação física e o mapeamento dos segmentos A, B, C, 5 e Z existentes. Cada
grupo físico começa por A; B, C, 5 e Z são opcionais e permanecem na ordem
definida pelo leiaute. Isto preserva agendamentos e efetivações que não tragam
todos os complementos.

Arquivos com mais de um lote sequencial do mesmo perfil também são lidos. Cada
lote conserva sua própria soma e detalhes.

## Segurança de conciliação

O retorno terá finalidade estrutural e de conferência. Mesmo quando
`production=True`, todo pagamento terá `is_settled=False`: não haverá baixa
automática enquanto não existir retorno real homologado e uma regra contratual
de liquidação salarial confirmada. `production` continua sendo validado como
booleano pelo envelope compartilhado.

São recusados envelope que não seja retorno `237/089`, serviço/forma/versão
diferentes de `C/30/01/045`, origem diferente do perfil CPF/CNPJ emitido pela
remessa, grupos sem A ou fora de ordem, sequenciais físicos inconsistentes,
aviso de débito não numérico, total financeiro inválido/divergente e arquivo de
fornecedor `C/20`. Ocorrências inesperadas continuam disponíveis para
conciliação, sem baixa.

## Fora de escopo

Não inclui baixa automática, cancelamento/manutenção de folha nem homologação
bancária. O retorno de fornecedor em conta, Pix, boleto, arrecadação e tributos
continua inalterado.

## Evidências

- Manual Multipag Bradesco v08, serviço 30, forma 01 e segmentos A/B/C/5/Z:
  <https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf>
- Leitor Bradesco atual do ACBr, revisado em julho de 2025.
- Remessa salarial já implementada: `BradescoPagForGenerator.generate_payroll`.

