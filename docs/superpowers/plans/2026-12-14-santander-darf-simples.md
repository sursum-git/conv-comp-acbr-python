# Plano: DARF Simples N3 Santander

**Meta:** converter o N3 de DARF Simples do ACBr para remessa Santander como
`C/22/18/030`, mantendo a divergência do manual público explícita.

**Escopo:** geração exclusiva de `DarfSimplesPayment`; sem manutenção, retorno
ou baixa automática.

**Risco principal:** o manual Santander v11.7 não confirma forma 18/N3 DARF
Simples. A implementação não deve ser descrita como homologada.

## Tarefas

- [x] Criar testes vermelhos de N3, totalização, lote exclusivo e rejeição de
  manutenção.
- [x] Estender a seleção federal Santander para `DarfSimplesPayment` usando o
  serializador comum e a forma `18`/versão `030` do ACBr.
- [x] Atualizar README e matriz de cobertura, distinguindo compatibilidade ACBr
  de aceitação bancária.
- [x] Executar testes focados e a suíte completa.
- [ ] Fazer revisão independente, commit, merge em `master`, push e verificar
  sincronização remota.
