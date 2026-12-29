# Sicoob: CNPJ alfanumérico em GPS e DARF

Para informar CNPJ alfanumérico do contribuinte em GPS, DARF normal ou DARF Simples, use `SicoobPagForGenerator().generate(remessa, tax_profile="acbr_compatibility")`. A mesma opção está disponível em `generate_batches` para lotes tributários. O comportamento padrão continua exigindo documentos numéricos; guias numéricas geram os mesmos bytes com ou sem a opção.

Informe o CNPJ sem pontuação, com 14 posições: as primeiras 12 são letras maiúsculas ASCII ou dígitos, e as duas últimas são dígitos. A biblioteca valida o formato, mas não os dígitos verificadores. O retorno preserva o documento alfanumérico e permanece para conferência, sem baixa automática. Não há cancelamento de guias Sicoob nesta API.

O perfil usa a [serialização N1–N3 do ACBr](https://github.com/joaoduarte19/ACBr/blob/main/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas), que admite `tcStrCNPJ`. O [guia Sicoob](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=29) ainda especifica a identificação como numérica. Confirme o leiaute e homologue com a cooperativa antes da produção.
