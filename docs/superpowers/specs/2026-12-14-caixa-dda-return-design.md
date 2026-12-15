# Captura DDA Caixa — desenho técnico

## Objetivo

Converter a captura DDA Caixa em um leitor Python próprio, somente para
conferência, para o retorno CNAB 240 `104/080` no lote `I/03/__/041`.

## Fonte e contrato

O MO37270 v036 define G obrigatório, H opcional e Y-03 opcional para a
Varredura DDA. A API pública será:

```python
parse_caixa_dda_return(content: bytes) -> CaixaDdaReturn
```

Ela não recebe `production`, não cria pagamentos nem `is_settled`, não baixa,
não agenda e não deduplica títulos ou eventos. As linhas físicas de cada
título serão preservadas em `raw_segments`.

Os modelos específicos da Caixa serão imutáveis e separados dos modelos DDA de
outros bancos: retorno, lote, título, parte, pagador, H e Y-03. O lote expõe a
inscrição de 15 posições retornada pela Caixa, convênio, compromisso, conta,
totais brutos/interpretados, aviso, ocorrências e títulos.

## Regras estruturais

- Aceitar somente bytes de registros Latin-1 de 240 posições, banco `104`,
  arquivo de retorno `080` e NSA numérico positivo.
- Exigir lote `I/03/__/041`, filler de posição 17 e trailer de lote com
  contagem física válida.
- No cabeçalho de lote, ler a inscrição nas posições 19–33; a partir do
  convênio, os campos ficam uma posição à frente do header financeiro comum.
- Agrupar somente `G`, `G/H`, `G/Y-03` e `G/H/Y-03`; rejeitar complemento
  órfão, repetido, fora de ordem ou sequencial físico inválido.
- Y-03 exige filler na posição 15, movimento `01`, identificador `03` e os
  85 espaços finais. G exige os fillers das posições 15 e 240; H exige o da
  posição 15.
- Manter `11111111` e `99999999` em campos `*_raw` e devolver `None` para a
  data interpretada. Valor nominal usa duas casas para moeda `09` e cinco nas
  demais; quantidade de moeda usa cinco.
- Validar formato e contagens dos totais do trailer; quantidade de moeda e
  aviso de débito devem ser zero. Não comparar seu total com G antes de um
  retorno Caixa homologado: a regra publicada do trailer enumera A/J/O/N/K,
  não G.
- Rejeitar o marcador de arquivo `PIX`; ele pertence ao perfil financeiro,
  não à captura DDA.

## Reuso deliberado

Reutilizar `_read_rows`, `_read_lots`, `_physical_groups`, `_occurrences`,
`_read_dda_date`, `_read_amount` e `_read_decimal`. Não chamar
`_read_caixa_return`: ele incorpora critérios de pagamento/baixa e o header
de lote financeiro de 14 posições, incompatíveis com DDA.

## Homologação

Antes de produção, confirmar em retorno real anonimizado o alcance do DDA do
convênio, os campos deslocados após o nome da empresa, os totais do lote e os
movimentos efetivamente devolvidos. A API continuará somente de conferência
mesmo após essa homologação.
