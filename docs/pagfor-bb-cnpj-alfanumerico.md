# BB: CNPJ alfanumérico em GPS e DARF

Para GPS, DARF ou DARF Simples, informe o CNPJ do contribuinte em `GpsPayment.contributor_id` (com `contributor_type="CNPJ"`) ou no `taxpayer_tax_id` da guia. Para aceitar letras, chame `PagForGenerator().generate(remessa, tax_profile="acbr_compatibility")`. A mesma opção funciona em `generate_batches` e com `cancel_scheduled=True`. Sem a opção, a validação original, numérica, permanece em vigor.

O formato aceito tem 14 posições sem pontuação: as primeiras 12 são letras maiúsculas ASCII ou dígitos e as duas últimas são dígitos. O gerador verifica o formato, mas não os dígitos verificadores. O cabeçalho da empresa permanece sujeito às regras BB existentes. O retorno preserva o CNPJ recebido, mas não dá baixa automática para identificação alfanumérica.

O perfil reproduz o [escritor BB do ACBr, segmentos N1–N3](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas); o leiaute BB de 2020 descreve o campo numérico, e não foi localizado leiaute bancário atual confirmando a mudança. Homologue o formato e cada operação no convênio antes de usá-los em produção.
