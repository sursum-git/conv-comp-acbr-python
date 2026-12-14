# Exclusão Bradesco de DARF Simples e GARE-SP

## Intenção

Permitir que `BradescoScheduleInstruction` cancele agendamentos de DARF
Simples (N3) e GARE-SP (N4), da mesma forma já suportada para GPS (N1) e
DARF normal (N2).

## Estado atual

`BradescoPagForGenerator` gera inclusões N3 na forma `18` e N4 nas formas
`22`, `23` e `24`, e o leitor de retorno preserva o Nosso Número necessário
para manutenção. A infraestrutura de manutenção já recompõe qualquer segmento
N, mas a seleção pública rejeita explicitamente `DarfSimplesPayment` e
`GareSpPayment`.

## Desenho escolhido

Ampliar o tipo de `BradescoScheduleInstruction.original_payment` para
`DarfSimplesPayment` e `GareSpPayment`. Para esses quatro tributos N1–N4,
aceitar somente `action="cancel"`: a linha N original é reconstruída sem
alterar seus campos fiscais; apenas a sequência física (9–13), o movimento
(`999` em 15–17) e o Nosso Número de retorno (38–57) mudam. O lote conserva
`C/22/<forma>/012`, a totalização financeira original e os trailers comuns.

Não será habilitado reagendamento dos N. O comando `519` não é necessário
para a exclusão, e a regra pública atual já limita os tributos N1/N2 a
cancelamento.

## Layout confirmado

O Multipag define no segmento N o movimento em 15–17, Seu Número em 18–37,
Nosso Número em 38–57, dados do contribuinte, pagamento e o complemento
fiscal em 111–230. G060 `9` representa exclusão e G061 `99` representa a
exclusão de detalhe previamente incluído. N3 é DARF Simples (forma `18`) e
N4 é GARE-SP, com as formas `22`, `23` e `24` para ICMS, DR e ITCMD.

Fonte: [Manual Multipag Bradesco, segmentos N e G060/G061](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=34).

## Fora de escopo

- Reagendar, bloquear ou liberar N1–N4.
- Cancelar FGTS O/W1, pois a manutenção atual envia apenas o registro
  principal.
- Adicionar N5–N9 ou alterar outros bancos.
- Inferir aceitação bancária sem retorno/homologação do convênio.

## Critérios de aceitação

- N3 e N4 geram uma remessa de exclusão válida com a forma original e `999`.
- Os campos fiscais de N3/N4, inclusive forma GARE-SP, permanecem idênticos à
  inclusão; somente sequência, movimento e Nosso Número mudam.
- N3/N4 rejeitam `reschedule`, Nosso Número inválido/repetido, lotes mistos e
  qualquer falha permanece atômica.
- GPS/DARF, A/B, J/J52 e O existentes permanecem compatíveis.
- README e matriz descrevem o novo limite e mantêm homologação pendente.
