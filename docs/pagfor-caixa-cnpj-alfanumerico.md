# Caixa: CNPJ alfanumérico em GPS e DARF

Para enviar CNPJ alfanumérico do contribuinte em GPS, DARF normal ou DARF Simples, informe-o em `GpsPayment.contributor_id` com `contributor_type="CNPJ"`, ou em `taxpayer_tax_id` da guia. Chame `CaixaPagForGenerator(...).generate(remessa, tax_profile="acbr_compatibility")`. O mesmo perfil funciona com lotes múltiplos, `CaixaTaxPrintPayment` e `CaixaLinkedFundsPayment` nos usos já aceitos desses complementos.

O perfil também funciona em `generate_tax_cancellation(..., tax_profile="acbr_compatibility")` e `generate_cancellation_batches(..., tax_profile="acbr_compatibility")`. A exclusão usa a guia original e continua sujeita às restrições de convênio, NSA e complementos existentes. A opção não altera bytes para guias com CPF/CNPJ numérico.

Informe o CNPJ sem pontuação e com 14 posições: as 12 primeiras são letras maiúsculas ASCII ou dígitos e as duas últimas são dígitos. O formato é validado, mas os dígitos verificadores não são conferidos. O cabeçalho da empresa e o CPF/CNPJ do favorecido de fundos vinculados mantêm as validações anteriores. Retornos com identificador alfanumérico ficam para conferência, sem baixa automática.

O [writer genérico ACBr N1–N3](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) grava o identificador pelo formatador `tcStrCNPJ`; o [manual Caixa MO37270](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=32) não confirma a aceitação de letras nesse campo. Homologue o formato e cada modalidade com a Caixa antes de usar em produção.

O mesmo perfil permite competência 13 em GPS; consulte [as condições e limites](pagfor-caixa-gps-competencia-13.md).
