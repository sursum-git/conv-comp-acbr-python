# PagFor Banco do Brasil — Boleto Segmento J

## Intenção

Expandir o PagFor Banco do Brasil para pagar boletos de cobrança por CNAB 240. Esta é a base para o PIX de boleto/QR pelo Segmento J52; tributos virão depois pelos segmentos N.

## Objetivos

- Adicionar um modelo público imutável para boleto de pagamento.
- Gerar um lote de serviço 98, forma de lançamento 31, com registros 0, 1, J, J52, 5 e 9 para uma remessa composta somente por boletos de outros bancos.
- Aceitar código de barras de 44 dígitos cujo banco não seja 001, nome e CPF/CNPJ do pagador e do beneficiário, vencimento, valor do título, desconto, acréscimo, data e valor de pagamento, referência do pagador e nosso número.
- Permitir desconto e acréscimo, inclusive zero, somente como valores explícitos já calculados pelo chamador; não calcular juros nem multa.
- Preservar o contrato atual: ASCII/maiúsculas, CRLF, 240 posições, `Decimal`, conteúdo nulo e diagnósticos em erro.

## Não objetivos

- Não misturar pagamentos em conta (Segmento A), boletos Banco do Brasil (forma 30) e boletos de outros bancos (forma 31) no mesmo lote ou remessa.
- Não implementar PIX/J52, QR Code, tributos/N, retorno, protesto, baixa ou cálculo de encargos.
- Não validar dígito verificador ou regras de negócio do código de barras; exigir somente 44 dígitos.
- Não integrar Odoo, API bancária ou homologação automática.

## Abordagens consideradas

1. Um gerador exclusivo de boleto: duplicaria cabeçalhos, trailers e diagnósticos do Banco do Brasil.
2. Estender a remessa atual para suportar tipo de lote explícito e Segmento J: escolhida. Reutiliza formato fixo, validação e contadores, sem misturar segmentos.
3. Implementar simultaneamente J, J52 e N: descartada; cada um exige modelos, validações e homologação próprios.

## Arquitetura escolhida

`BoletoPayment` e uma parte identificada simples para o J52 entrarão em `src/pagfor/models.py`. `PaymentRemittance` aceitará uma tupla homogênea de `AccountPayment` ou `BoletoPayment`; a geração diagnosticará mistura de tipos. `PagForGenerator` continuará sendo a entrada pública.

O adaptador Banco do Brasil usará serviço `98` e forma `31` para pagamentos de títulos de outros bancos. Para cada `BoletoPayment`, gerará o Segmento J e o J52 convencional obrigatório, atualizando quantidade de registros e total do lote. PIX/J52 não faz parte desta etapa: o J52 atual identifica as partes do boleto convencional.

## Contrato público proposto

```python
boleto = BoletoPayment(
    barcode="00193373700000001000500940144816060680935031",
    beneficiary_name="FORNECEDOR MODELO",
    due_date=date(2026, 12, 20),
    title_amount=Decimal("100.00"),
    discount=Decimal("0.00"),
    addition=Decimal("0.00"),
    payment_date=date(2026, 12, 20),
    payment_amount=Decimal("100.00"),
    payer_reference="PEDIDO-42",
    our_number="123",
    payer=IdentifiedParty(name="EMPRESA MODELO", tax_id="12345678000195"),
    beneficiary=IdentifiedParty(name="FORNECEDOR MODELO", tax_id="11222333000181"),
)
result = PagForGenerator().generate(PaymentRemittance(..., payments=(boleto,)))
```

## Critérios de aceite

- Uma remessa de um boleto gera seis linhas de 240 caracteres: 0, 1, J, J52, 5 e 9.
- O Segmento J contém os dados de boleto e o J52 convencional identifica pagador e beneficiário; o lote usa serviço 98 e forma 31.
- O trailer soma apenas `payment_amount` dos Segmentos J e conta todos os registros físicos, inclusive J52.
- A remessa rejeita código de barras não numérico, fora de 44 dígitos ou iniciado por 001, valores monetários negativos ou com fração de centavo e mistura com Segmento A.
- Testes cobrem boleto com desconto/acréscimo e os diagnósticos; não dependem de conectividade ou relógio atual.

## Próximos incrementos

Após o Segmento J: PIX de boleto/QR pelo J52. Depois: tributos pelos segmentos N, um subtipo por vez.
