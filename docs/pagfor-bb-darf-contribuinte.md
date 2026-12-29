# Banco do Brasil: identificação alternativa em DARF

Para DARF N2 ou DARF Simples N3, deixe `taxpayer_tax_id` vazio na guia e encapsule-a em `DarfContributorPayment(payment=guia, contributor_type=tipo, contributor_id=identificacao)`. A identificação deve conter de 1 a 14 dígitos, com valor diferente de zero. Os tipos disponíveis são `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE`.

Use esse objeto como pagamento na remessa. Ele também pode ser encapsulado em `BBTaxSegmentBPayment` e, externamente, em `BBPaymentWithComplementaryInformation`. A exclusão de agendamento e os arquivos multilote seguem as opções existentes do gerador BB. O segmento B tributário continua disponível somente para inclusão.

A serialização segue o [manual de particularidades BB de novembro de 2020](https://pt.scribd.com/document/596309402/Manual-de-Particularidades-do-BB-para-Pagamentos-no-CNAB240-11-2020), páginas 18 e 19. Por ser uma versão histórica, confirme o leiaute e homologue com o banco antes do uso. No retorno, NIT e CEI continuam sujeitos às regras de baixa já implementadas; NB, título, DEBCAD e referência permanecem para conferência, sem baixa automática.
