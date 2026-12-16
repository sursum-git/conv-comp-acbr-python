# Ordem de Pagamento Banrisul — plano de implementação

**Objetivo:** acrescentar remessa segura de OP à disposição ao gerador Banrisul.

**Especificação:** `docs/superpowers/specs/2026-12-16-banrisul-order-payment-design.md`

## Tarefa 1 — Modelo público e remessa válida

- Criar `PostalAddress` e `BanrisulOrderPayment` em `src/pagfor/models.py` e
  exportá-los na API pública.
- Escrever primeiro testes posicionais para A/B, cabeçalho `C/20/10/107`,
  totais e mais de uma OP.
- Implementar serializadores locais em `src/pagfor/banrisul.py`, sem alterar
  o comportamento genérico de `AccountPayment`.
- Executar `pytest -q tests/test_pagfor_banrisul.py`.

## Tarefa 2 — Validação e isolamento de lote

- Escrever primeiro testes para dados obrigatórios, limites de campo, data de
  pagamento, CEP/agência, valor nominal e mistura de modalidades.
- Implementar validação atômica e separar OP de crédito, TED, Pix, boleto,
  arrecadação e tributos.
- Confirmar regressão do crédito Banrisul e executar os testes do módulo.

## Tarefa 3 — Documentação, verificação e publicação

- Atualizar README e matriz de cobertura com API, limites e homologação.
- Rodar a suíte completa e `git diff --check`.
- Solicitar revisão independente, corrigir achados importantes e publicar no
  `master` após nova verificação.
