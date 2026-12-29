# Sicredi: CNPJ alfanumérico em tributos federais

GPS, DARF e DARF Simples aceitam CNPJ alfanumérico do contribuinte com `tax_profile="acbr_compatibility"` em `SicrediPagForGenerator.generate()` ou `generate_batches()`. Informe as 14 posições sem pontuação, com letras maiúsculas ASCII ou números nas 12 primeiras e dois dígitos ao final. A biblioteca valida o formato, mas não os dígitos verificadores. Sem a opção, a validação numérica anterior é mantida.

O perfil funciona nas remessas legadas `082/042` e nas atuais `089/012`; no perfil atual, use também `concession_layout="current_089_012"`. A exclusão estrutural atual preserva a identificação original, e `parse_sicredi_tax_return()` mantém o CNPJ alfanumérico para conferência, sem baixa automática. Os demais campos e restrições de cada perfil continuam vigentes.

O [guia Sicredi v1.5, seção 5.9](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) descreve o identificador do contribuinte como campo `X(014)`; o [escritor Sicredi do ACBr](https://github.com/joaoduarte19/ACBr/blob/main/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas) usa o tipo `tcStrCNPJ` nas três guias. O guia não confirma expressamente a aceitação bancária de CNPJ com letras nesses campos: homologue cada operação e o cancelamento no convênio antes do uso em produção.
