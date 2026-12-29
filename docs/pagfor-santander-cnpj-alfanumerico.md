# Santander: CNPJ alfanumérico em GPS e DARF

Para enviar CNPJ alfanumérico do contribuinte em GPS, DARF ou DARF Simples, use `SantanderPagForGenerator().generate(remessa, tax_profile="acbr_compatibility")`. A opção também funciona em `generate_batches` e na manutenção tributária. Os formatos numéricos continuam aceitos; sem a opção, a validação anterior permanece.

Informe o CNPJ sem pontuação, com 14 posições: as 12 primeiras são letras maiúsculas ASCII ou dígitos, e as duas últimas são dígitos. A biblioteca valida o formato, sem verificar os dígitos verificadores. O retorno preserva o documento, mas mantém identificações alfanuméricas para conferência, sem baixa automática.

Essa opção reproduz o [escritor base do ACBr, segmentos N](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas). O [manual Santander v11.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=27) ainda descreve o campo de GPS e DARF como numérico; por isso, a opção não pode ser combinada com `federal_tax_profile="santander_010"`. O DARF Simples em lote 030 já é compatibilidade ACBr, sem confirmação no manual atual. Confirme o leiaute e homologue cada modalidade com o banco antes de usar em produção.
