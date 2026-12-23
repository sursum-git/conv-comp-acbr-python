# Banrisul Pix B05 por ISPB — plano de implementação

**Objetivo:** serializar Pix B05 por ISPB no BanriPag sem mudar os bytes da
rota B05 por COMPE.

## Escopo concluído

- [x] Extrair a seleção comum de câmara/ISPB para Pix por chave e B05.
- [x] Emitir `888`, preservar COMPE/agência/conta e preencher B.233--240.
- [x] Validar ISPB de oito dígitos diferente de zero e continuar rejeitando
  COMPE zero.
- [x] Cobrir offsets, regressão COMPE, erros e cancelamento `A999`.
- [x] Atualizar exemplo, matriz de cobertura e limites de homologação.

## Limites

- Não usar `000` como COMPE inferido para a rota B05/ISPB.
- Não declarar aceite bancário ou baixa automática antes de homologação.
