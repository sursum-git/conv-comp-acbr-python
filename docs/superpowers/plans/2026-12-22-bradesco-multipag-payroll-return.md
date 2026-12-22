# Retorno de folha Bradesco Multipag — plano de implementação

**Objetivo:** disponibilizar a conferência do retorno `237/089/C/30/01/045`
sem criar baixa automática.

**Arquitetura:** novo módulo de parser salarial, reutilizando o envelope e as
dataclasses do retorno de conta Bradesco. O parser atual de fornecedor segue
restrito a `C/20`.

**Spec:** `docs/superpowers/specs/2026-12-22-bradesco-multipag-payroll-return-design.md`

## Restrições

- Aceitar A obrigatório e B/C/5/Z opcionais, na ordem física do Multipag.
- Validar envelope 237/089, sequências físicas, totais e estrutura de lote.
- Preservar ocorrências e complementos suspeitos para conferência, mas rejeitar
  total financeiro inválido ou divergente.
- Forçar `is_settled=False`, inclusive em produção.
- Não alterar rotas de remessa ou outros leitores Bradesco.

### Task 1: parser salarial e API pública

**Arquivos:**

- Criar: `tests/test_pagfor_bradesco_payroll_return.py`
- Criar: `src/pagfor/bradesco_payroll_return.py`
- Alterar: `src/pagfor/__init__.py`

- [x] Escrever testes vermelhos para A/B/Z, A/C/Z, leitura de campos, ausência
  de baixa, isolamento de C/20 e rejeição de forma/versão, sequência e grupo
  físico inválidos.
- [x] Executar o recorte para confirmar a falha por API ausente.
- [x] Implementar o leitor mínimo reutilizando `_read_multipag_return`,
  `_physical_groups`, `_payment` e as dataclasses existentes.
- [x] Exportar somente `parse_bradesco_payroll_return`.
- [x] Executar os testes focados e a regressão dos retornos Bradesco.

### Task 2: documentação e verificação

**Arquivos:**

- Alterar: `README.md`
- Alterar: `docs/pagfor-cobertura.md`

- [x] Documentar a API, perfil suportado, interpretação para conferência e
  limite explícito de `is_settled=False`.
- [x] Rodar a suíte completa e revisão independente.
- [x] Publicar em `master`.

