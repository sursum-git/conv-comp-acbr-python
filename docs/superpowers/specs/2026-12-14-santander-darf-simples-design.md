# DARF Simples Santander N3 — desenho

## Objetivo

Converter a variante de remessa DARF Simples que o ACBr grava para Santander:
um lote exclusivo `C/22/18/030` com segmento N e complemento N3, usando o
modelo público existente `DarfSimplesPayment`.

## Escopo

- Gerar N3 com a receita fixa `6106  `, forma `18`, período em `DDMMAAAA`,
  receita bruta, percentual e parcelas financeiras; rejeitar `due_date`, que
  não existe no N3.
- Reutilizar `_federal_tax_segment`, preservando referência e Nosso Número de
  20 posições como já ocorre no N1/N2 Santander.
- Manter lote homogêneo, sequenciamento, total financeiro e limite de 99.999
  guias.
- Cobrir CPF/CNPJ, offsets, totalização, mistura e falhas atômicas por testes.

## Limites deliberados

- Somente inclusão de remessa.
- Não habilitar `SantanderTaxScheduleInstruction` para N3.
- Não criar leitor de retorno nem baixa automática para N3.
- Não inferir que o banco aceitará o arquivo sem homologação de convênio.

## Evidência e divergência de leiaute

O escritor ACBr Santander herda o N3 genérico e seleciona forma `18`, versão
de lote `030`; o serializador comum define receita `6106` e todos os offsets
do complemento. Essa é a referência de compatibilidade desta conversão.

O manual público Santander YLEC_2403 v11.7 (junho de 2026) não lista a forma
18 nem DARF Simples: sua nomenclatura N3–N5 é usada para tributos veiculares.
Por isso esta capacidade será documentada como **perfil ACBr não confirmado
pelo manual público** e exigirá uma remessa aceita pelo convênio antes de uso
em produção.

## Decisão

Implementar a serialização para preservar paridade com o componente ACBr, sem
mascarar a divergência documental. O comportamento ficará isolado no adaptador
Santander: os demais bancos continuam usando o helper compartilhado como hoje.

## Alternativas recusadas

1. Manter a rejeição indefinidamente: evitaria risco, mas deixaria uma
   operação do ACBr sem conversão apesar de a biblioteca poder gerar e testar
   o arquivo de forma determinística.
2. Declarar a operação confirmada pelo Santander: o manual atual contradiz
   essa afirmação.
3. Adicionar manutenção ou retorno N3: não há offsets Santander confirmados
   para essas operações.
