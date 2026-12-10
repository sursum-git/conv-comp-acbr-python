# PagFor Banco do Brasil — IPVA (N/N5)

## Intenção

Gerar pagamentos de IPVA em CNAB 240 do Banco do Brasil, reproduzindo o segmento N com o complemento N5 do ACBr.

## Objetivos

- Expor `IpvaPayment` imutável e específico para a guia.
- Gerar um único registro N de 240 posições por pagamento, em lote exclusivo serviço `98` e forma `25`.
- Informar receita, CPF/CNPJ, exercício, RENAVAM, UF, município, placa, opção de pagamento e novo RENAVAM.
- Totalizar o valor informado da guia e retornar diagnóstico sem conteúdo parcial em erro.

## Não objetivos

- Calcular IPVA, descontos, vencimento ou parcela.
- Implementar DPVAT, licenciamento, retorno ou uma abstração genérica N5/N6/N7.

## Abordagens consideradas

1. Modelo específico `IpvaPayment`: escolhida, pois N5 tem campos veiculares e opção de pagamento próprios.
2. Modelo genérico N567: descartado; antecipa regras incompatíveis de DPVAT e licenciamento.
3. CNAB bruto: descartado; transfere validações e offsets para o integrador.

## Arquitetura

`IpvaPayment` receberá receita, CPF/CNPJ e nome do contribuinte, exercício, RENAVAM, UF, município, placa, opção de pagamento, novo RENAVAM, valor, data de pagamento, referência e nosso número. O complemento N5 ocupa o final do registro N: receita, tipo e documento, literal `25`, exercício, RENAVAM, UF, município, placa, opção, novo RENAVAM, 55 espaços e 10 zeros. O valor financeiro da guia será usado no N e nos trailers.

## Critérios de aceite

- IPVA válido gera registros 0, 1, N, 5 e 9 em ASCII, 240 posições e CRLF; o cabeçalho do lote usa `9825`.
- CPF e CNPJ usam `02` e `01`, respectivamente; campos numéricos obedecem às larguras do ACBr.
- Dados inválidos ou lote misto retornam diagnóstico e `content=None`.
- Fluxos já publicados permanecem inalterados; a homologação BB é obrigatória antes de produção.
