# PagFor Banco do Brasil — DARJ (N/N8)

## Intenção

Gerar DARJ do Rio de Janeiro em CNAB 240 Banco do Brasil com modelo Python específico.

## Objetivos

- Criar `DarjPayment` imutável.
- Gerar um único N físico, completado pelos campos N8, com lote serviço `98` e forma `21`.
- Informar contribuinte, inscrição estadual, documento de origem, valores, vencimento e período/parcela.
- Validar e nunca devolver conteúdo parcial.

## Não objetivos

- Não calcular tributos, multas, mora ou atualização.
- Não implementar retorno, conciliação ou tributos estaduais genéricos.

## Abordagens consideradas

1. Modelo específico: escolhida; reproduz o N8 sem misturar layouts estaduais.
2. Modelo estadual genérico: descartada por diferenças estruturais entre estados.
3. CNAB bruto: descartado por expor o layout ao integrador.

## Arquitetura

`DarjPayment` receberá receita, CPF/CNPJ, nome, inscrição estadual de 8 dígitos,
documento de origem de 16, principal, atualização monetária, mora, multa,
vencimento, período/parcela `MMAAAA`, pagamento, referência e nosso número.
O N8 terá os campos nessa ordem e totalizará principal + atualização + mora + multa.

## Critérios de aceite

- Um DARJ válido gera 0, 1, N, 5 e 9 de 240 ASCII/CRLF e cabeçalho `9821`.
- Dados inválidos e lote misto retornam diagnóstico sem conteúdo.
- Fluxos publicados não mudam; homologação BB é obrigatória.
