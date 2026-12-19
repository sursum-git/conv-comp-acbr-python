# Retorno de folha Sicredi: desenho

## Objetivo

Ler retornos Sicredi de folha salarial no perfil exclusivo
`748/082/C/30/01/042`, sem declarar compatibilidade com o leitor atual de
pagamentos em conta `089/C/20/*/045`.

## API e modelos

Expor `parse_sicredi_payroll_return(content, *, production=False)` e os tipos
próprios `SicrediPayrollReturn`, `SicrediPayrollReturnBatch`,
`SicrediPayrollReturnPayment` e `SicrediPayrollReturnAuthentication`.

Os modelos aproveitam os campos comuns de retorno A/B/Z, mas são separados dos
tipos `SicrediAccountReturn*` para impedir mistura de versões, serviço e regras
de B.

## Leitura estrutural

- Arquivo: banco `748`, retorno (`2`), versão `082`, 240 posições e CRLF.
- Lote: `C/30/01/042`; a identidade da empresa deve coincidir com o header do
  arquivo.
- Cada empregado é A seguido de B; Z é aceito somente após A+B e é opcional,
  pois o banco o envia quando há autenticação de pagamento efetivado.
- A preserva data/valor agendados e efetivos, referências e ocorrências.
- B preserva CPF e complemento bruto, com a cauda de folha: posição 226 em
  branco, SIAPE `000000` e ISPB `00000000`.
- Z preserva autenticação, protocolo e ocorrências.
- Contagens e totais de lote/arquivo são conferidos. O total de lote é a soma
  dos valores agendados dos segmentos A.

## Política de conciliação

Enquanto não houver um retorno real homologado, `is_settled` ficará sempre
`False`, inclusive com `production=True`. O parser expõe as ocorrências (`00`
e `03` indicam efetivação segundo o manual, `01` saldo insuficiente, `02`
cancelamento, e códigos alfanuméricos adicionais são preservados) para que o
integrador concilie ou decida a baixa fora da biblioteca.

## Fora do escopo

- Baixa automática ou alteração de estado no ERP.
- Conversão entre o retorno de folha `082/042` e o retorno de fornecedores
  `089/045`.
- Aceitação de arquivos multilote acima do limite contratual de 70 lotes.

## Fonte

O manual de Folha Sicredi v10.1 (fev/2025) define A, B, trailers e o Z de
retorno. Uma nota interna menciona `089` para o erro HL, mas as tabelas do
produto fixam o perfil `082/042`; a implementação segue as tabelas.

Fonte: <https://www.sicredi.com.br/media/produtos/filer_public/2025/03/06/manual_folha_de_pagamento_cnab_240_v10_1.pdf>
