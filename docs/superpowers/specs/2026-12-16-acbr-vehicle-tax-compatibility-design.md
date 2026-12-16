# PagFor — tributos veiculares genéricos de compatibilidade ACBr

## Intenção

Permitir que os adaptadores de fornecedores que já oferecem
`tax_profile="acbr_compatibility"` gerem os segmentos N5 (IPVA), N6
(DPVAT) e N7 (licenciamento) em CNAB 240, a partir dos modelos públicos
já existentes.

## Escopo

- Reutilizar `IpvaPayment`, `DpvatPayment` e `LicensingPayment`.
- Manter `tax_profile="acbr_compatibility"` como opt-in explícito e exigir
  lote homogêneo de uma única classe de guia.
- Aplicar aos envelopes compartilhados de Cresol, Safra e Unicred, e aos
  envelopes próprios de CECRED/Ailos e HSBC legado.
- Gerar N5/N6/N7 com 240 posições, formas `25`, `27` e `26`,
  respectivamente, e trailer financeiro igual à soma das guias.
- Validar e documentar os offsets físicos definidos no CNAB 240 FEBRABAN
  v10.11: complemento 111--230 e ocorrências 231--240.
- Preservar os adaptadores específicos de Banco do Brasil, Itaú e
  Santander, que possuem regras e contratos próprios.

## Fora de escopo

- N4/GARE-SP genérico: os códigos de forma e regras não são uniformes no
  fonte ACBr nem nos convênios.
- Segmento W informativo genérico e leitura N4--N7 de retorno.
- Declarar que CECRED/Ailos, Cresol, Safra, Unicred ou HSBC aceitam essas
  guias: a estrutura será compatível com CNAB/ACBr, mas requer arquivo
  aceito e homologação do banco.

## Layout e regras

O detalhe N usa a base CNAB já usada por N1--N3: banco, lote `0001`,
registro `3`, sequencial, segmento `N`, movimento `000`, referência do
pagador, Nosso Número, nome, data e valor. O complemento ocupa exatamente
120 posições:

| Guia | Forma | Complemento específico |
| --- | --- | --- |
| IPVA | `25` | receita, identificação do contribuinte, exercício, RENAVAM, UF, município, placa, opção de pagamento e novo RENAVAM |
| DPVAT | `27` | mesmos campos veiculares, com opção de pagamento literal `5` |
| Licenciamento | `26` | mesmos campos veiculares, opção literal `5`, retirada do CRLV e novo RENAVAM |

Receita tem seis posições; tipo/documento fiscal têm 2/14; exercício,
RENAVAM, UF, município e placa têm 4/9/2/5/7; a reserva final completa a
posição 230. Ocorrências ficam em branco nas posições 231--240, como no
perfil de compatibilidade N1--N3.

## Critérios de aceite

- Cada gerador de compatibilidade aceita cada uma das três guias somente
  com `tax_profile="acbr_compatibility"` e gera linhas ASCII de 240
  posições com CRLF.
- Cabeçalho de lote usa serviço `22` e a forma correta; os trailers contam
  uma linha N por guia e somam o valor da guia.
- Testes posicionais independentes verificam campos 111--230 e a largura
  de N5, N6 e N7.
- Lotes mistos, campos inválidos e mistura com opções de arrecadação/Pix
  falham sem conteúdo parcial.
- A matriz de cobertura deixa explícito que estes perfis não são
  homologação bancária.
