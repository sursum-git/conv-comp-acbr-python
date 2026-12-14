# Plano: retorno BB O/W/Z de arrecadação e FGTS

**Meta:** ler grupos `O → W* → Z?` do retorno BB, conservar W bruto e manter
baixa automática bloqueada para qualquer grupo com complemento W.

**Escopo:** `bb_concession_return.py`, testes do parser BB e documentação de
cobertura. A remessa O/W1 já publicada não será alterada.

**Riscos principais:** associação física incorreta de Z, mudança regressiva de
baixa O/Z convencional, e interpretação indevida de W/FGTS.

## Tarefas

- [ ] Criar testes vermelhos para O/W*/Z, dois pagamentos, W bruto, bloqueio de
  baixa e ordens inválidas.
- [ ] Adicionar `raw_w_complements` compatível ao modelo de retorno BB.
- [ ] Reutilizar `_physical_groups` para validar e agrupar O/W/Z; conservar Z e
  bloquear baixa quando houver W.
- [ ] Executar testes focados e a suíte completa.
- [ ] Atualizar README e matriz de cobertura com a leitura manual de W/FGTS.
- [ ] Fazer revisão independente, commit, merge em `master`, push e verificar
  sincronização remota.
