# Plano: Ordem de Pagamento Bradesco

**Objetivo:** implementar a inclusão de OP Bradesco forma `10`, com uma API
dedicada e sem regressão nos pagamentos em conta.

## Regras de trabalho

- Usar o manual Multipag Bradesco v08 (jul/2025) e os fontes atuais do ACBr.
- Implementar somente o contrato confirmado: arquivo `089`, lote
  `C/20/10/045`, A/B e lote homogêneo; ler o retorno `10` apenas para
  conferência.
- Não alegar homologação, baixa automática, cancelamento ou manutenção.

## Etapas

- [x] Confirmar no writer ACBr os campos específicos de OP e registrar os
  offsets usados: forma `10`; o writer preserva câmara, banco, agência, conta
  e DVs informados, sem default OP.
- [x] Escrever testes posicionais que inicialmente falham: bytes A/B, dois
  pagamentos, totais, dados inválidos, lote misto e OP não aceita por
  `AccountPayment` simples.
- [x] Criar `BradescoOrderPayment`, exportá-la e integrá-la à união de
  `PaymentRemittance`.
- [x] Implementar o serializador OP e o dispatch exclusivo no gerador Bradesco.
- [x] Ler o retorno OP A/B/C/5/Z para conferência, inclusive `00`, `5I` e `5J`,
  sem baixa automática.
- [x] Adicionar exemplo `--op`, documentação de cobertura e README.
- [x] Executar testes direcionados, a suíte completa, revisão, commit, merge no
  `master`, push e verificação do remoto.
