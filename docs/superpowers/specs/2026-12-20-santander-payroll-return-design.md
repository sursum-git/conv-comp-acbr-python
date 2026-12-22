# Retorno de folha Santander CNAB 240 — desenho

## Objetivo

Ler o retorno da folha Santander `033/060/C/30/01|05/031` por
`parse_santander_payroll_return(content, production=False)`, preservando os
campos A/B e os controles CNAB sem transformar a ocorrência em baixa
automática.

## Contrato público

A nova função retorna `SantanderAccountReturn` e reutiliza os respectivos
batch e payment já públicos. Isso preserva a forma de A/B, valores, datas,
documento, ocorrências e total, sem criar um segundo modelo para os mesmos
campos físicos. `parse_santander_account_return()` continua restrito a
fornecedores `C/20` e `C/23`; a rota explícita evita interpretar por engano
um retorno de folha como fornecedor.

`parse_santander_return()` também despacha `C/30/01|05/031` para esta rota e
mantém a ordem física de lotes mistos.

## Validação e leitura

O arquivo deve ser retorno `033/060`; cada lote deve ser
`C/30/01/031` ou `C/30/05/031`, com cabeçalho/trailer de lote, identidade de
empresa igual entre header de arquivo e lote, contagem CNAB válida e total
financeiro legível. Cada empregado é exatamente `A → B`: B é obrigatório,
C/Z, B repetido, segmentos fora de ordem e sequência física inválida são
rejeitados.

Os offsets A/B já usados pelo leitor Santander de conta coincidem com o
manual de folha: referência empresarial, Nosso Número, datas e valores de A,
e CPF/documento, vencimento e valor documental de B. A lista de ocorrências é
preservada. Um total inválido não apaga os lançamentos, mas os deixa em
conferência como nas demais rotas Santander.

O header de empresa da folha usa agência, conta de 11 posições e DV em
posições diferentes do retorno de fornecedores. A rota própria não chama
`_origin()` do fornecedor nem usa `production=True` para tentar baixa.

## Segurança operacional

Todo pagamento de folha retorna `is_settled=False`, inclusive com produção,
ocorrência `00`, valores e controles coerentes. A documentação não alegará
homologação. Retorno real anonimizado e aceite do convênio continuam
necessários antes de decidir critérios de liquidação.

## Fora do escopo

- baixa automática, conciliação produtiva, cancelamento ou manutenção;
- Z, C, B opcional/repetido, outras formas de folha e multilote de remessa;
- alterar o contrato de retorno de fornecedores.

## Evidências

- O manual Santander Folha CNAB 240 YLEC_2402 v12.1 define o retorno
  `033/060/C/30/01|05/031`, A/B e trailers.
- O leitor atual de fornecedores já lê os offsets de A/B, mas restringe sua
  rota a `C/20`/`C/23`.
- A remessa nova emite esses mesmos A/B e formas, permitindo testes
  posicionais sintéticos consistentes.

Manual oficial: <https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf>
