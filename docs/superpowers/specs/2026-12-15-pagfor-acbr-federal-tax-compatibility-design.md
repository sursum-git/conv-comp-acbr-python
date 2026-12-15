# Tributos Federais ACBr PagFor — Design

## Objetivo

Adicionar remessa fonte-compatível de GPS (N1), DARF (N2) e DARF Simples
(N3) aos adaptadores CECRED, Cresol, Safra, Unicred Cooperativa e HSBC.
O objetivo é reaproveitar o serializador CNAB 240 já usado por Banrisul e
Sicoob sem apresentar os layouts como homologados pelos bancos.

## Escopo

- API pública única: `generate(remittance, tax_profile="acbr_compatibility")`.
- Lote exclusivo e homogêneo de `GpsPayment`, `DarfPayment` ou
  `DarfSimplesPayment`.
- Serviço `22`; forma `17` para GPS, `16` para DARF e `18` para DARF
  Simples.
- Envelopes: CECRED `045`, Cresol `012`, Safra `000`, Unicred `042` e
  HSBC `020`.
- Atualização de exemplos, matriz de cobertura e testes posicionais.

## Fora de escopo

- Homologação bancária, transmissão, retorno e baixa automática.
- Formas N4–N9, DARJ, FGTS, Pix genérico e segmento C.
- Opções públicas para serviço, forma ou indicador de débito do lote de
  tributos: a fonte ACBr fixa esses valores.

## Abordagens consideradas

1. Duplicar a serialização N em cada adaptador. Rejeitada: os campos N1/N2/N3
   já são comuns e a duplicação tornaria correções fiscais inconsistentes.
2. Aceitar guias tributárias no fluxo padrão de cada banco. Rejeitada: poderia
   habilitar um layout não homologado sem o opt-in explícito e misturar tipos
   de lote incompatíveis.
3. Usar um perfil explícito com núcleo compartilhado. Escolhida: preserva a
   compatibilidade atual, reproduz a herança do ACBr e deixa o risco de
   homologação visível ao integrador.

## Arquitetura

`_cnab240_federal_tax.py` permanece responsável pelo registro N e pelos
complementos N1/N2/N3. Ele receberá o perfil genérico de receita, referência
e Nosso Número. Os adaptadores que já usam `_SupplierBatch` receberão um
hook de tributos; CECRED e HSBC usarão builders próprios; Unicred usará um
lote `042` dedicado, como seus perfis O e Pix.

Cada adaptador validará que o perfil tributário não seja combinado com DDA,
concessionária ou Pix. A geração rejeita lote misto, dado inválido em item
posterior e mais de 99.999 guias antes de serializar o arquivo.

## Decisões

- `DarfSimplesPayment.due_date` deve ser `None`; N3 usa receita fixa `6106`.
- Referência da empresa e Nosso Número aceitam vazio e ocupam espaços no N.
- O mês 13 de GPS é permitido, reproduzindo a semântica já usada pelo
  serializador compartilhado para a competência de décimo terceiro.
- O termo “compatibilidade ACBr” significa paridade com a fonte Delphi
  analisada, não aceite de arquivo pelo banco.

## Critérios de aceite

- Cada banco gera 240 posições por registro, cabeçalho e trailer corretos e
  lote `C/22/<forma>/<versão>` para as três guias.
- Totais e sequências físicas correspondem a um N por guia.
- Perfis inválidos e combinações incompatíveis retornam diagnóstico sem
  conteúdo parcial.
- A suíte completa permanece verde.
