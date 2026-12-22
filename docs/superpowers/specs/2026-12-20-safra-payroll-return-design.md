# Retorno de folha Safra Produto 590 — desenho

## Objetivo

Ler o retorno da folha Safra Produto 590 por
`parse_safra_payroll_return(content, production=False)`, no envelope
`422/103/C/30/01/046`, sem abrir a rota de fornecedores `C/20/000`.

## Contrato público

O retorno terá tipos próprios de folha para não interpretar o segmento B de
matrícula, e-mail e celular como o B convencional de fornecedor. A estrutura
comum de A — referências, Nosso Número, datas, valores, ocorrências e
autenticação Z — será reaproveitada. O parser de fornecedores continuará
restrito a `parse_safra_account_return()`.

## Validação

O arquivo exige banco `422`, retorno `2`, versão `103`, nome `BANCO SAFRA S/A`,
sequencial válido, contagens de arquivo/lote e o perfil de lote
`C/30/01/046`. O header de lote deve repetir a identidade de empresa do
header de arquivo, trazer `HD01`, indicador de débito `01` e campos reservados
conformes. Cada empregado é fisicamente `A → B` ou `A → B → Z`; B é
obrigatório e Z é único/opcional. O parser preserva as ocorrências e rejeita
segmentos, sequências, controles ou preenchimentos reservados inválidos.

O trailer lê o total nominal; divergência não descarta os lançamentos, mas
bloqueia a baixa automática.

## Liquidação

`is_settled` é verdadeiro somente quando `production=True`, A possui ocorrência
exatamente `00`, há Z válido com autenticação e protocolo, Nosso Número, datas
e valores efetivos são válidos, o valor efetivo coincide com o agendado, as
datas são coerentes e o total do lote confere. Confirmação/agendamento,
portabilidade, devolução, ausência de Z ou qualquer divergência seguem para
conferência.

## Fora do escopo

- cancelamento, manutenção, nova remessa ou transmissão;
- outras formas de folha, C/D/5 e Z repetido;
- alterar o leitor Safra de fornecedores;
- inferir liquidação sem os controles do retorno.

## Evidências

- O manual Safra Produto 590 define retorno de confirmação e liquidação,
  arquivo `422/103`, lote `C/30/01/046`, A/B/Z e ocorrência `00` como crédito
  efetivado.
- O provider Safra do ACBr usa o leitor CNAB 240 genérico; a limitação atual é
  apenas a rota Python de fornecedores em `C/20/000`.

Manual oficial: <https://www.safra.com.br/data/files/B0/45/B8/C1/8BC12810A19612F7E42EF9C2/Layout_de_Arquivo_Folha_CNAB_240_Safra_V202207_visaocliente.pdf>
