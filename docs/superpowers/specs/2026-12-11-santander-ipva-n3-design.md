# Santander PagFor — inclusão de IPVA N3

## Intenção

Gerar inclusão de IPVA no segmento N3 do Santander, usando o leiaute CNAB 240 v11.7 e o modelo público `IpvaPayment` já existente.

## Objetivos

- Emitir arquivo `033/060`, lote `C/22/25/010` e um N3 de 240 posições por guia.
- Usar um serializador próprio para N3, sem reutilizar o layout genérico N567.
- Escrever CPF como `01` e CNPJ como `02`, conforme N003 do manual Santander.
- Validar documento, RENAVAM, UF, município, placa, opção de pagamento e valores antes da geração.
- Nunca retornar arquivo parcial: qualquer erro retorna diagnóstico e `content=None`.

## Fora de escopo

- DPVAT/N4, licenciamento/N5, consulta Detran, retorno e manutenção do IPVA.
- Cálculo de imposto, desconto, vencimento ou parcelas.
- Alterar os perfis Santander existentes de GPS/N1 e DARF/N2.

## Abordagens consideradas

1. Reutilizar N567: descartada porque mistura regras de outros bancos e já tem offsets incompatíveis com N3 Santander.
2. Montar N3 no fluxo genérico de tributos: descartada porque a versão `010` e o mapeamento N003 do Santander precisam ficar isolados.
3. **Criar `_santander_ipva.py` e despachá-lo no gerador Santander:** escolhida; concentra os 240 caracteres e reduz o risco de regressão nos demais tributos.

## Arquitetura

`_santander_ipva._ipva_segment(payment, sequence)` retorna o N3 e os centavos. O gerador Santander aceita somente um lote homogêneo de `IpvaPayment`, usa serviço `22`, forma `25` e versão `010`; os cabeçalhos e trailers existentes continuam responsáveis pelo envelope CNAB e pela totalização.

O N3 usa referências nas posições 18–57, contribuinte/dados financeiros em 58–110 e o complemento IPVA em 111–230. A receita é zero, o Nosso Número de inclusão fica em branco, o identificador é `25` e as ocorrências de remessa ficam em branco.

## Contrato e validações

- `revenue_code` aceita vazio ou `000000` e é serializado com seis zeros; `our_number` e `due_date` devem estar vazios/ausentes; `discount` deve ser zero.
- CPF e CNPJ são numéricos, têm comprimento correto e dígitos verificadores válidos. N003 recebe `01` para CPF e `02` para CNPJ.
- RENAVAM antigo tem nove dígitos; o novo tem onze, podendo chegar já alinhado em doze com zero à esquerda. Pelo menos um deve ser significativo. O N3 reserva doze posições ao novo RENAVAM.
- UF é `SP`, `PR` ou `MG`; município tem cinco dígitos significativos; placa é `LLLNNNN`; opção está entre `1` e `8`; valor é `Decimal` positivo com duas casas.

## Critérios de aceite

- Arquivo válido contém cinco linhas CNAB de 240 posições com CRLF, lote `C/22/25/010`, N3 `25`, total e contagens corretos.
- Testes posicionais cobrem CPF e CNPJ, todos os campos N3, dois IPVA no mesmo lote e versões/totalizadores.
- Testes de erro cobrem guia inválida na segunda posição, lote misto, DPVAT/licenciamento e wrapper de manutenção, assegurando atomicidade.
- README e matriz de cobertura registram escopo e homologação Santander.
