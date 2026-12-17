# Retorno Santander multilote misto — desenho

## Objetivo

Ler um arquivo financeiro Santander 060 que contenha, em lotes separados e
ordenados, pagamentos em conta (A), boletos (J), tributos sem barras (N) e
arrecadação (O), sem reimplementar os leitores especializados.

## API

- Expor `parse_santander_return(content: bytes, *, production: bool = False)`.
- Retornar `SantanderReturn` com os metadados do arquivo e `batches` na ordem
  física. Cada item de `batches` é o dataclass já público do leitor específico:
  `SantanderAccountReturnBatch`, `SantanderBoletoReturnBatch`,
  `SantanderTaxReturnBatch` ou `SantanderConcessionReturnBatch`.
- As funções específicas existentes permanecem sem alteração de contrato.

## Regras

- O dispatcher aceita somente C/20 01/03/05/45 e C/23/03 para A; C/20
  30/31/47 para J; C/22 e C/14 nas formas tributárias já aceitas para N; e
  C/22/11 para O.
- A confirmação de cada família preserva o mesmo critério do leitor dedicado:
  A usa seu controle próprio; J/N/O usam o controle financeiro mais estrito.
- Depois do despacho, as verificações de chaves repetidas e identidades são
  reaplicadas dentro da respectiva família em todos os lotes do arquivo.
- DDA I/03/020 (G/H/Y) não entra nessa API e deve orientar o uso de
  `parse_santander_dda_return`.
- Um lote inválido invalida o arquivo inteiro; a função não retorna resultado
  parcial.

## Fora do escopo

- Misturar DDA com retorno financeiro.
- Alterar regras de baixa, campos ou leiautes dos parsers individuais.
- Homologação de retorno bancário real.
