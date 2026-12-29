# Bradesco: CNPJ alfanumérico em GPS e DARF

Para informar CNPJ alfanumérico do contribuinte em GPS, DARF ou DARF Simples, chame `BradescoPagForGenerator().generate(remessa, tax_profile="acbr_compatibility")`. A mesma opção funciona em `generate_batches` e na exclusão tributária existente, inclusive com os complementos de inclusão já suportados. Guie-se pelos demais requisitos de cada modalidade. Sem a opção, a validação numérica original é mantida.

Informe o CNPJ sem pontuação e com 14 posições: as primeiras 12 são letras maiúsculas ASCII ou dígitos e as duas últimas são dígitos. O formato é validado, mas os dígitos verificadores não são conferidos. O documento da empresa no cabeçalho mantém suas regras anteriores. O retorno preserva o documento alfanumérico para conferência e não realiza baixa automática.

O [writer N1–N3 do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) usa `tcStrCNPJ` para a identificação do contribuinte. O [manual Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=35) ainda descreve o campo como numérico. A inclusão, o cancelamento e o retorno com letras precisam ser homologados com o banco. O perfil `febraban_compatibility` continua separado para tributos veiculares.
