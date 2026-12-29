# Conta do favorecido em pagamentos Caixa

O pagamento em conta exige um `Beneficiary` com `bank_account` do tipo
`BankAccount`. Se a conta estiver ausente ou tiver outro tipo, o gerador
retorna `GenerationResult` sem conteúdo, com diagnóstico `invalid_field`,
campo `bank_account` e referência do pagamento. A mesma regra vale para
exclusões e arquivos com vários lotes; a presença de um pagamento inválido
impede a geração de conteúdo parcial.

Os campos da conta informada continuam sujeitos às validações específicas da
modalidade. Essa validação não comprova a titularidade da conta nem substitui
a homologação com a Caixa.
