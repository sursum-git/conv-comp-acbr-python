# Plano de implementação — Ordem de Pagamento Itaú

**Objetivo:** Cobrir a OP SISPAG Itaú em remessa, retorno conservador e
manutenção, sem alterar as formas de transferência já existentes.

**Arquitetura:** Um modelo imutável próprio representa o favorecido e a agência
de saque. Um escritor A-only reutiliza cabeçalhos/trailers e validações CNAB do
adaptador Itaú. O parser ganha a forma 10 em um caminho que impede baixa
automática. A manutenção reutiliza o layout A já existente.

## Etapas

- [x] Adicionar `ItauOrderPayment` ao modelo, união de remessa e export público.
- [x] Escrever testes vermelhos posicionais e de validação para a remessa A-only.
- [x] Implementar a serialização exclusiva `C/20/10/040` e atualizar exemplo/documentação/matriz.
- [x] Aceitar retorno A/B/C/Z da forma 10, mantendo `is_settled=False`.
- [x] Habilitar forma 10 para manutenção 517/519/999 e testar.
- [ ] Executar testes focados e a suíte completa; revisar, integrar em `master` e publicar.

## Critérios de aceitação

- OP produz somente A por pagamento e trailers com total/contagem corretos.
- Agência de saque é preservada e conta/DAC são zeros no segmento A.
- CPF/CNPJ, referência, data, valor e agência inválidos descartam a remessa de
  forma atômica.
- OP não mistura com pagamentos convencionais e `AccountPayment` com
  `transfer_method="OP"` continua inválido.
- Retorno forma 10 preserva os dados físicos, mas não causa baixa automática.
- Os movimentos de manutenção geram segmento A/forma 10 e requerem Nosso Número.
