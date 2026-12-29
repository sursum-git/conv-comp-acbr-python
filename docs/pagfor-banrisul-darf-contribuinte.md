# DARF Banrisul com outros identificadores de contribuinte

`DarfContributorPayment(darf, contributor_type, contributor_id)` aceita `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE` em DARF normal (N2) e DARF Simples (N3). Informe a guia `DarfPayment` ou `DarfSimplesPayment` com `taxpayer_tax_id=""`; um documento preenchido é rejeitado para não ser descartado. O identificador deve ser numérico, não zerado e ter até 14 dígitos; o gerador não valida os dígitos verificadores desses identificadores.

A inclusão usa `BanrisulPagForGenerator().generate(remessa)` e gera arquivo `041/107`, lote `C/22/16/012` ou `C/22/18/012`, com um segmento N por guia. No mesmo lote, é permitido misturar inscrições alternativas e CPF/CNPJ da mesma modalidade; N2 e N3 usam lotes separados. `generate_batches` aceita esses lotes também com `tax_profile="acbr_compatibility"`.

Para exclusão use `generate_tax_cancellation`, com a guia original, o convênio da inclusão e o NSA posterior ao último arquivo enviado. O segmento N preserva os dados e usa movimento `999`; a mesma opção pode ser selecionada com `operations=("cancel_tax", ...)` em `generate_batches`. Repetições de guia ou Nosso Número informado são rejeitadas. A chave e o total usados pelo banco para localizar a exclusão precisam de confirmação na homologação.

`parse_banrisul_tax_return` preserva o tipo e o identificador; o retorno permanece para conferência (`is_settled=False`). A aceitação de remessas e retornos depende de homologação do convênio. [Manual BanriPag, N2/N3 e notas N003/N004](https://pt.scribd.com/document/806738088/Banrisul-Contas-a-Pagar-Brr-Layout-Febraban-Cnab-240-Versao-14-06-24) · [Testes](../tests/test_pagfor_banrisul_darf_contributor.py)

O leitor valida o código de tributo contra o lote. [Detalhes](pagfor-banrisul-retorno-forma-tributaria.md).
