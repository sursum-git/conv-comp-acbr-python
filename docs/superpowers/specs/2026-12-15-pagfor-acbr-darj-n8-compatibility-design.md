# PagFor — DARJ N8 em compatibilidade ACBr

## Intenção

Disponibilizar a geração de `DarjPayment` para Santander, Bradesco e
Sicoob sem alterar as rotas bancárias já existentes. O objetivo é reproduzir
o comportamento observado nos writers Delphi do ACBr, para permitir testes e
integração gradual; não é uma afirmação de aceite ou homologação do convênio.

## Escopo

- Criar um núcleo compartilhado para validar e serializar DARJ/N8 no formato
  genérico herdado pelo ACBr.
- Expor o opt-in `darj_profile="acbr_compatibility"` nos geradores Santander,
  Bradesco e Sicoob.
- Gerar lote homogêneo e exclusivo de `DarjPayment`, com até 99.999 guias.
- Documentar o uso e acrescentar exemplos executáveis para os três bancos.
- Cobrir envelopes, offsets N8, totalização, referências vazias, validações,
  atomicidade, DDA incompatível e limite do lote.

## Fora do escopo

- Homologação, baixa automática ou parser de retorno DARJ nesses três bancos.
- Instruções de manutenção/agendamento de DARJ.
- Alterar os perfis manuais existentes de tributos, sobretudo o Bradesco
  `012/01` de N1--N4.
- Implementar o segmento C genérico ou corrigir outras lacunas do ACBr.

## Evidência de origem

Na revisão ACBr `2784a56`, os três writers herdam
`TArquivoW_CNAB240.GeraSegmentoN8`: receita numérica formatada com mínimo
visual de quatro posições, identificação do contribuinte, inscrição estadual,
origem, quatro valores de 15 posições, vencimento, período de seis posições e
dez espaços finais.

| Banco | Arquivo | Serviço / forma / versão | Indicador de débito |
| --- | --- | --- | --- |
| Santander | `060` | `C/22/21/030` | branco |
| Bradesco | `089` | `C/22/21/040` | branco |
| Sicoob | `087` | `C/22/21/012` | `01` (débito em conta) |

O Bradesco é deliberadamente `040`: o writer Delphi usa `040` quando o lote
contém somente N; `012/01` é a rota manual existente e não deve ser
reutilizada para afirmar compatibilidade bancária do DARJ.

Fontes: [writer base N8](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas),
[Santander](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas),
[Bradesco](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas) e
[Sicoob](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas).

## Contrato público

Cada gerador aceitará `darj_profile: str | None = None`. Somente
`"acbr_compatibility"` habilita a rota. Valor inválido produz diagnóstico no
campo `darj_profile`; sem o opt-in, `DarjPayment` continua fora da rota padrão.
No Bradesco e no Sicoob, `dda=True` é incompatível com o perfil e deve produzir
diagnóstico no campo `dda`.

O núcleo usa `DarjPayment` já público. Ele aceita receita de um a seis dígitos,
serializada como número de pelo menos quatro posições e completada à direita até
seis; inscrição estadual e documento de origem são completados com zeros à
esquerda; período/parcela aceita até seis dígitos e é completado à esquerda.
Referência do pagador e Nosso Número vazios geram os respectivos campos em
branco. O lote é atômico: qualquer guia inválida não retorna conteúdo.

## Abordagens consideradas

1. Incluir DARJ nos builders normais de cada banco. Rejeitada: mistura regras
   manuais e de compatibilidade e torna o envelope Bradesco incorreto.
2. Criar builders dedicados, apoiados por um serializador N8 comum. Escolhida:
   preserva as rotas existentes, reduz duplicação e torna o opt-in explícito.
3. Criar uma abstração genérica de envelopes para todos os bancos. Rejeitada
   agora: amplia o escopo e mascara diferenças de cabeçalho/trailer que ainda
   precisam de validação por banco.

## Decisões e riscos

- O perfil será descrito como compatibilidade de fonte ACBr, não como
  homologação bancária.
- O Sicoob reutiliza o trailer tributário que reserva 199 posições em branco.
- Santander preserva a reserva de arquivo em branco usada na rota atual.
- Não há nova dependência externa ou mudança no modelo de domínio.
- Ruling: a orientação do usuário é seguir autonomamente sem confirmação por
  entrega; este desenho aplica o perfil opt-in mais conservador. Custo se a
  decisão estiver errada: uma integração pode precisar escolher um envelope
  homologado distinto, mas a rota nova fica isolada e removível.
