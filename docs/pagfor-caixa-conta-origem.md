# Conta de origem Caixa

Para a conta da empresa, informe `Company.bank_account.account_type` como `None` ou `"01"` e deixe `payment_account_number=None`. Os cabeçalhos contêm agência, conta e dígitos, mas não têm campo separado para outro tipo ou número de conta de pagamento. A biblioteca rejeita esses dados para não descartá-los silenciosamente.

A regra também se aplica à folha, aos perfis de tributos, às exclusões e aos arquivos multilote. O número da conta continua seguindo o formato definido pelo convênio Caixa. Esta validação não confirma a habilitação da conta nem substitui a homologação.

[Manual Caixa MO37270, campos 0.14–0.16 e 1.16–1.18](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=11)
