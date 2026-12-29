# DARF Sicredi com outros identificadores de contribuinte

`DarfContributorPayment(darf, contributor_type, contributor_id)` permite informar `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` ou `REFERENCE` em DARF normal (N2) e DARF Simples (N3). Passe o `DarfPayment` ou `DarfSimplesPayment` original com `taxpayer_tax_id=""`; um documento preenchido é rejeitado para não ser descartado. O identificador deve ser numérico, não zerado e ter até 14 dígitos. A classe não valida os dígitos verificadores desses tipos.

Use `SicrediPagForGenerator().generate(remessa, concession_layout="current_089_012")` para o perfil atual. Guias do mesmo tipo com CPF/CNPJ ou com identificador alternativo podem compor o mesmo lote. O perfil legado `082/042` também aceita o wrapper, mantendo sua versão anterior. Não misture N2 e N3 no mesmo lote.

A exclusão no perfil atual usa `generate_cancellation` com a remessa original e a referência do pagamento. O leitor `parse_sicredi_tax_return` preserva a identificação e mantém `is_settled=False` para os tipos alternativos, mesmo em produção. A aceitação e o retorno real devem ser homologados com a cooperativa.

[Guia Sicredi, campos N2/N3 e nota N002](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Testes](../tests/test_pagfor_sicredi_darf_contributor.py)
