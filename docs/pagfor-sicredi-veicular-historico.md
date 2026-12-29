# Tributos veiculares Sicredi no leiaute histórico

`SicrediPagForGenerator().generate(remessa, historical_taxes=True)` aceita um lote exclusivo e homogêneo de `IpvaPayment`, `DpvatPayment` ou `LicensingPayment`. O arquivo usa `748/082/C/22/25|27|26/042`, com até 10.000 guias e um segmento N por guia. Informe `our_number=""`; `payer_reference` pode ficar em branco. Os campos e valores são os mesmos dos modelos veiculares compartilhados pelo pacote.

O escritor Sicredi do ACBr gera N5–N7, mas seu registro tem 239 posições. Esta implementação acrescenta um espaço reservado, completando 240, e segue o formato Sicredi da receita: quatro a seis dígitos alinhados à esquerda no campo de seis posições. Esta correção de estrutura não comprova o aceite pela cooperativa. A documentação atual do Sicredi não lista as formas 25–27: confirme se o convênio aceita a modalidade e homologue antes de usar em produção.

`parse_sicredi_historical_tax_return` e `parse_sicredi_legacy_return` leem esses retornos no perfil `082/042`, preservando os dados e eventuais complementos. A leitura serve para conferência e mantém `is_settled=False`. Não há cancelamento nem baixa automática para estas guias. O perfil atual `089/012` continua limitado a GPS, DARF e DARF Simples.

[Escritor Sicredi do ACBr, N5–N7](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L551-L612) · [Manual Sicredi atual](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Testes focados](../tests/test_pagfor_sicredi_historical_vehicle.py)
