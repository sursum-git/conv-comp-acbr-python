# Retorno N3 Santander — desenho

## Objetivo

Ler o DARF Simples N3 que o perfil ACBr emite em `C/22/18/030`, sem apresentar
essa compatibilidade como aceite ou liquidação do Santander.

## Contrato

- `parse_santander_tax_return` aceita a forma `18` e expõe período, receita
  bruta, percentual, principal, multa e juros.
- `parse_santander_return` encaminha o lote N3 para o mesmo leitor tributário.
- N3 permanece exclusivamente para conferência: `is_settled` é sempre `False`,
  inclusive com `production=True` e comprovante Z.

## Limites

O manual público Santander não lista a forma `18`; a fonte ACBr e o escritor
Python a emitem como perfil de compatibilidade. A entrega não altera remessa,
não habilita baixa automática e não substitui homologação ou retorno real.
