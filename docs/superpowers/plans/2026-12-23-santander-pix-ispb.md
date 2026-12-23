# Santander Pix B05 por ISPB — plano de implementação

**Objetivo:** emitir Pix B05 Santander por ISPB sem alterar os bytes do B05
por COMPE.

## Escopo concluído

- [x] Selecionar `bank_code="000"` com ISPB explícito como rota distinta.
- [x] Manter câmara Pix `009`, zerar A.21--23 e gravar B.233--240.
- [x] Preservar corrente, poupança e conta de pagamento com segmento C.
- [x] Cobrir ISPB normal/zero, offsets, erros e exemplo executável.
- [x] Documentar que `888` é TED, não Pix, e exigir homologação.

## Limites

- ISPB não habilita Pix por chave nem TED nesta entrega.
- O retorno Pix B05 continua para conferência, sem baixa automática.
