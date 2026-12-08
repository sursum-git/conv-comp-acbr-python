# PagFor Banco do Brasil — GPS (N/N1)

## Intenção

Permitir o pagamento de GPS por CNAB 240 Banco do Brasil, com todos os tipos
de identificação aceitos no complemento N1.

## Objetivos

- Criar o modelo imutável `GpsPayment`.
- Aceitar CNPJ, CPF, NIT/PIS/PASEP, CEI, NB, título, DEBCAD e referência.
- Gerar um único registro físico N por GPS, completado pelos campos N1.
- Usar lote exclusivo de pagamentos diversos: serviço `98`, forma `17`.
- Validar dados e retornar diagnósticos sem conteúdo parcial.
- Incluir testes posicionais, exemplo executável e documentação.

## Não objetivos

- Não calcular valores, código de receita, competência ou regras previdenciárias.
- Não implementar GPS com código de barras, retorno, conciliação ou outros
  tributos N2–N9.
- Não validar a existência do contribuinte nos sistemas do governo.

## Abordagens consideradas

1. CNPJ/CPF apenas: simples, mas rejeita identificadores GPS legítimos.
2. Identificador tipado e genérico: escolhida; cobre os oito códigos do
   manual BB sem expor registros CNAB ao integrador.
3. Campos CNAB livres: descartada por transferir ao integrador a validação do
   layout.

## Arquitetura

`GpsPayment` entrará em `PaymentRemittance.payments` e terá: `revenue_code`,
`contributor_type`, `contributor_id`, `contributor_name`, `competence`,
`tax_amount`, `other_entities_amount`, `monetary_update_amount`,
`payment_date`, `payer_reference` e `our_number`.

`contributor_type` será uma string pública limitada a `CNPJ`, `CPF`,
`NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE`; o gerador a
converterá para `01`, `02`, `03`, `04`, `06`, `07`, `08` e `09` no N1. O
identificador será ASCII numérico de até 14 posições, preenchido à esquerda
com zeros. `competence` será a string `MMAAAA`, preservando o formato exato
do arquivo e evitando um dia artificial.

O registro N conterá os campos comuns e, nas posições 111–230, o N1: receita
(6), tipo (2), identificação (14), literal `17`, competência (6), valor do
tributo, outras entidades e atualização monetária (15 cada), 45 espaços e
10 zeros. O total de pagamento será a soma dos três valores.

## Critérios de aceite

- Uma GPS válida gera 0, 1, N, 5 e 9, cada um com 240 caracteres ASCII e CRLF.
- O cabeçalho de lote usa `9817`; o N traz exatamente o complemento N1.
- Cada tipo de identificação aceita pelo BB produz o código correto.
- Lotes GPS não podem misturar DARF, boletos ou pagamentos em conta.
- Dados inválidos resultam em diagnóstico com referência e `content=None`.
- Os fluxos publicados de conta, boleto, PIX e DARF permanecem inalterados.
- Homologação do arquivo pelo Banco do Brasil continua obrigatória.
