# PagFor Banco do Brasil — DARF Simples (N/N3)

## Intenção

Gerar DARF Simples em CNAB 240 Banco do Brasil por um modelo Python específico.

## Objetivos

- Criar `DarfSimplesPayment` imutável.
- Gerar um N físico com complemento N3, em lote serviço `98`, forma `18`.
- Informar contribuinte CNPJ/CPF, período, receita bruta, percentual, principal, multa e juros.
- Validar campos e descartar a remessa inteira em erro.

## Não objetivos

- Não calcular tributos, percentual, multa ou juros.
- Não implementar retorno ou outros subtipos N.

## Abordagens consideradas

1. Modelo específico: escolhida; campos N3 não se confundem com DARF normal.
2. Unificar DARFs: descartada por misturar regras e campos.
3. CNAB bruto: descartado por expor o layout ao integrador.

## Arquitetura

`DarfSimplesPayment` terá receita fixa `6106` gravada pelo gerador, CPF/CNPJ,
nome, período `date`, receita bruta, percentual `Decimal` (até cinco posições
com duas decimais), principal, multa, juros, data de pagamento, referência e
nosso número. O total será principal + multa + juros. O N3 conterá receita,
tipo `01` CNPJ ou `02` CPF, identificação, literal `18`, período, receita
bruta, percentual, valores e 21 espaços finais.

## Critérios de aceite

- Um pagamento gera registros 0, 1, N, 5 e 9 de 240 posições ASCII/CRLF.
- Cabeçalho usa `9818`; N3 traz `6106` e `18` nas posições corretas.
- Lote não mistura outros pagamentos; erros retornam diagnóstico e sem conteúdo.
- Conta, boleto, PIX, DARF e GPS permanecem inalterados.
- Homologação BB é obrigatória.
