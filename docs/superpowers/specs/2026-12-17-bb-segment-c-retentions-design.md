# Segmento C de retenções do Banco do Brasil — desenho

## Objetivo

Completar no adaptador Banco do Brasil a remessa e a leitura do Segmento C
de fornecedores em conta, seguindo o comportamento observável do ACBr,
sem alterar os contratos existentes de Bradesco ou do retorno BB legado.

## Escopo funcional

- Criar `BBRetentionPayment`, que associa somente um `AccountPayment` a uma
  tupla não vazia de `Cnab240Retention`.
- Para cada retenção, a remessa BB deve emitir um C após A e após B quando o
  A exigir B. O C tem sequencial físico próprio, é contado no trailer e não
  entra no total financeiro, que continua sendo o valor de A.
- No C do BB, as posições 128–240 ficam em branco. `payment_account` não é
  um campo aceito pelo leiaute BB e deve gerar diagnóstico antes de devolver
  bytes.
- O retorno deve preservar o atual `credited_payment_account` de C legado e
  também expor C BB estruturado em `BBAccountReturnPayment.retentions`.
- O leitor deve aceitar: C com sequencial físico Python, C com o sequencial
  repetido pelo ACBr e C sem sequencial, já tolerado pelos fixtures atuais.
- C estruturado fica para conferência (`is_settled=False`), inclusive se A
  veio confirmado; não há amostra BB homologada que autorize baixa automática
  com retenções. Ocorrências não confirmadas também bloqueiam a baixa.

## Compatibilidade e validação

- `BradescoRetentionPayment` e a serialização Bradesco existente permanecem
  byte a byte compatíveis: `_segment_c` conserva sua conta de pagamento por
  padrão.
- `BBAccountScheduleCancellation`, Pix, boleto, guia e lotes mistos não
  aceitam `BBRetentionPayment`.
- O limite de detalhes do BB considera A, B opcional e todos os C antes da
  formatação do cabeçalho, para que a validação seja atômica.
- A API pública exporta o novo wrapper. O novo campo de retorno é acrescentado
  no fim do dataclass, preservando construtores posicionais existentes.

## Fora do escopo

- Homologação bancária, transmissão e decisão de baixa em produção.
- Retenções para Pix, boleto, arrecadação ou guias tributárias BB.
- Alterar layouts de outros bancos.

## Evidência de origem

O escritor e o leitor `PagFor.BancodoBrasil` do ACBr 2784a56 tratam o C
como complemento de A/B. O escritor histórico repete o sequencial de C;
o adaptador Python emitirá sequencial físico único e aceitará os dois
formatos no retorno.
