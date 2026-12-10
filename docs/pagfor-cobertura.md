# Cobertura das remessas ACBrPagFor em Python

A comparação cobre os 14 escritores bancários de remessa do ACBr na revisão `2784a56` e as operações públicas do pacote Python. Os arquivos de retorno, o envio ao banco e as APIs Pix são fluxos separados. A homologação de uma remessa depende do convênio, da versão do leiaute e de uma resposta do banco. [Escritores Delphi por banco](https://github.com/frones/ACBr/tree/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos) · [Adaptadores Python](../src/pagfor) · [Modelos de entrada](../src/pagfor/models.py)

| Estado | Como interpretar |
| --- | --- |
| I | Implementado. O adaptador gera a variante indicada, coberta por testes locais. |
| P | Pendente de conversão. Há código específico ou documentação bancária identificada para iniciar o trabalho. |
| H | Pendente de confirmação do leiaute ou de homologação. Falta evidência suficiente para habilitar a operação nesse banco. |
| F | Fonte defeituosa ou incompleta para essa variante. A conversão precisa de um leiaute que resolva a lacuna. |
| — | Não aplicável ao caminho Delphi analisado. O escritor do banco omite a chamada ao complemento ou só grava a variante convencional. |

## Conta, boleto, Pix e arrecadação

No retorno do BB, o leitor de pagamentos em conta atende o serviço 20 com segmentos A e complementos B/C/Z. O A preserva os 30 caracteres do nome nas posições 44–73 do manual. O leitor Delphi usa 20 posições para o nome. Datas e valores agendados e efetivos são expostos separadamente. [Leitor Delphi do BB](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.LerTxtRetorno.pas#L96-L160) · [Segmento A no manual BB](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9) · [Testes de retorno em conta](../tests/test_pagfor_bb_account_return.py)

O leitor de retorno do BB cobre lotes C/98/11 com O e Z opcional. No O, o leitor genérico Delphi extrai 15 caracteres para o Nosso Número. O leiaute do BB reserva 20 posições (143–162), todas preservadas no Python. [Leitor Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L1412-L1450) · [Leiaute BB](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24) · [Testes O/Z](../tests/test_pagfor_bb_concession_return.py)

A/B descreve o pagamento em conta. J/J52 descreve o boleto convencional. J53 identifica o vínculo DDA. A coluna Pix trata da cobrança paga pela remessa com dados do QR no J52. Em O, os números indicam serviço/forma de lançamento e a cobertura se limita a guias liquidadas com o próprio O. Cada banco na tabela aponta para seus testes.

| Banco | A/B | J e J52 | J53 | Pix no J52 | O |
| --- | --- | --- | --- | --- | --- |
| [001 Banco do Brasil](../tests/test_pagfor_banco_do_brasil.py) | I A · P B | I outros bancos, 31 | — | I chave + TXID no boleto 31 | I 98/11, inclusão e exclusão |
| [033 Santander](../tests/test_pagfor_santander.py) | I, inclui Pix por chave 45 com conta | I | — | I estático/dinâmico, 47 | I 22/11 |
| [041 Banrisul](../tests/test_pagfor_banrisul.py) | I, inclui Pix por chave 45 | I | — | — | I 22/11 |
| [077 Inter](../tests/test_pagfor_inter.py) | I | I | H | I estático/dinâmico, 47 | I 20/11 |
| [085 CECRED/Ailos](../tests/test_pagfor_cecred.py) | I | I | I com `dda=True` | H | H |
| [104 Caixa](../tests/test_pagfor_caixa.py) | I | I | — | — | I 22/11 |
| [133 Cresol](../tests/test_pagfor_cresol.py) | I | I | H | — | H |
| [136 Unicred Cooperativa](../tests/test_pagfor_unicred_cooperativa.py) | I conta · H Pix por chave | I | H | — | H |
| [237 Bradesco](../tests/test_pagfor_bradesco.py) | I conta · H Pix por chave | I | H | I estático/dinâmico, 47 | I 22/11 |
| [269 HSBC legado](../tests/test_pagfor_hsbc.py) | I | I | — | H | I 20/13 |
| [341 Itaú](../tests/test_pagfor_itau.py) | I, inclui Pix por chave 45 | I | — | I estático/dinâmico, 47 | I 20/13 |
| [422 Safra](../tests/test_pagfor_safra.py) | I | I | H | I estático/dinâmico, 47 | H |
| [748 Sicredi](../tests/test_pagfor_sicredi.py) | I, inclui Pix por chave 45 | I | H | I dinâmico, 47 | I 22/11 |
| [756 Sicoob](../tests/test_pagfor_sicoob.py) | I conta · F Pix por chave | I | H | — | I 22/11 |

O J da classe base chama J52 e J53. Banco do Brasil, Banrisul, Caixa, HSBC, Itaú e Santander sobrescrevem J e chamam somente J52 entre esses dois complementos. Para os oito que herdam J, a lista de J53 pode estar vazia. A Ailos documenta quando incluir o vínculo DDA. No Inter e no Safra, a cobrança Pix gera três linhas físicas por pagamento (J, J52 convencional e J52 Pix). [Despacho dos complementos de J](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L493-L627) · [Orientação DDA da Ailos](https://www.ailos.coop.br/releases/mudanca-no-pagamento-por-arquivo)

Na transferência Pix por chave do Itaú, a forma 45 usa câmara 009 e identificação 04 nas posições 113–114 de A. O segmento B indica o tipo de chave (01 a 04) nas posições 15–16 e a chave nas posições 128–227. O ACBr permite escrever TXID em 33–62, e o manual SISPAG reserva essas posições em branco. Bradesco e Unicred têm variantes Delphi de B pendentes de conversão. [Escritor Itaú](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L269-L388) · [SISPAG, segmentos A e B e notas 35–40](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=60) · [Escritores bancários](https://github.com/frones/ACBr/tree/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos)

No Banrisul, o lote de fornecedores 20/45 usa a câmara 009 ou, com ISPB, 888. No B, o TXID opcional ocupa 33–67. A iniciação 03 identifica o CPF/CNPJ em 18–32 e deixa 128–226 em branco. Os tipos 01, 02 e 04 usam 128–226 para a chave. Embora o Delphi escreva `PixMensagem` em 68–127, o banco atribui 68–123 ao tipo da conta na iniciação 05 e 124–127 a ocorrências do retorno. Na transferência por chave essas posições ficam em branco. [Manual BanriPag, seções 4.1.1.1 e 4.1.1.3](https://banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf#page=18) · [Escritor A/B Banrisul](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L212-L329)

O Santander gera a forma 45 com os dados bancários do favorecido em A e a chave em 128–226 de B. Para chave CPF/CNPJ, o número também é informado em 19–32. O adaptador usa 68–127 para a mensagem e mantém 33–67 em branco. O manual reserva o TXID desse segmento para QR e indica C para conta de pagamento. [Manual Santander v11.7, notas G032–G035](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=48) · [Escritor A/B Santander](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L205-L295)

No Sicredi, a transferência Pix usa a forma 45 com sequencial próprio para cada A e B. A identificação 03 utiliza a inscrição em B (18–32) e deixa a chave em branco nas posições 128–226. Telefone, e-mail e chave aleatória usam o campo da chave. A forma de iniciação 05 por dados bancários permanece pendente e requer outro leiaute de B. [Guia Sicredi, seção 5.5](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Escritor A/B Sicredi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L219-L345)

### Transferência Pix por chave no Sicoob

O guia do Sicoob coloca a transferência Pix (forma `45`) no lote `045`. A nota G031 exige 38 espaços e o tipo da conta de destino nas posições 216–217 de A. Em B, a G101 destina 33–67 ao TXID, desconsiderado na transferência, e reserva 68–127 em branco. Telefone, e-mail e chave aleatória vão em 128–226. O quadro de B exige a inscrição do favorecido em 18–32. A G101 descreve 128–226 para os tipos 01, 02, 04 e 05 e deixa em aberto o preenchimento para o tipo 03 (CPF/CNPJ). [Guia de pagamentos Sicoob, capítulo 7 e notas G031, G100 e G101](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=48)

O escritor Sicoob do ACBr atribui a versão padrão `000` à forma 45. Em B grava o indicador do tipo de chave e, a seguir, os campos convencionais de endereço, vencimento e valores. Essa sequência ocupa a área destinada à chave e o escritor não lê `PixChave`. Para habilitar o Pix em Python é necessário escrever a variante bancária de B e o cabeçalho compatível. Para a iniciação por CPF/CNPJ, falta confirmar com o banco, ou por uma remessa aceita e anonimizada, como preencher 128–226. [Seleção da versão de lote no Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas#L119-L141) · [Gravação do segmento B](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas#L174-L222)

### Transferência Pix por chave na Unicred

O escritor Delphi usa a versão de lote `042`; em B grava o tipo de chave em 15–16, um espaço em 17, TXID em 33–62, mensagem em 63–127 e chave em 128–226. O cabeçalho recebe a informação 1 (103–142) e A recebe a informação 2 (178–217) prontas do chamador. [Cabeçalho Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L122-L163) · [Segmentos A/B Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L208-L329)

A especificação de integração da Unimed Lavras indica serviço/forma `20/45`, câmara `009` e versão de lote `046`. Ela cita os tipos de chave 1–4, define a informação 10 em 33–67 de B e coloca o CPF/CNPJ em 128–226 para o tipo 3. O guia de Pix atribuído à Unicred em uma publicação de terceiro descreve a forma 45 com iniciação `005` em três posições. Esse exemplo cobre dados bancários. Para habilitar a transferência por chave, falta o leiaute do convênio ou uma remessa aceita e anonimizada que confirme a versão do lote, o preenchimento das informações 1 e 2 e os campos de B para iniciações por chave, inclusive o alinhamento do código, o TXID, a mensagem e o CPF/CNPJ. [Especificação EDI Unimed Lavras, seção 5.1](https://pt.scribd.com/document/694772019/Analise-de-Negocios-Requisito-4654338) · [Guia reproduzido de Pix Unicred, seções 1.1–1.3](https://pt.scribd.com/document/1069441894/Febraban310723-1011-PIX-UNICRED)

### Transferência Pix por chave no Bradesco

O Multipag v6 confirma a forma `45`, a câmara `009` e a marca `PIX` em 172–174 do cabeçalho de arquivo. O Delphi gera lote `045`, indicador de débito `01` e um sequencial por linha física. Em B, o quadro da página 19 e o escritor reservam 33–67 ao TXID, 68–127 à mensagem e 128–226 à chave. O texto da nota G101 também cita 63–127 para a mensagem, com sobreposição ao TXID. [Manual Multipag, segmento B](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=19) · [Escritor Bradesco](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L98-L208)

Para gerar A com apenas a chave e o CPF/CNPJ, falta definir como preencher a informação 2 em 178–217. A nota G031 descreve inscrição, ISPB e tipo de conta. O escritor Delphi recebe o campo pronto em `Informacao2`. O manual consultado não esclarece quando omitir o ISPB e o tipo de conta no pagamento por chave. Em B, a G101 orienta preencher 128–226 para telefone, e-mail e chave aleatória, mas não especifica o conteúdo para a iniciação `03` (CPF/CNPJ). Para fechar esses pontos, é suficiente uma orientação do banco sobre os dois campos, ou amostras aceitas de A/B com dados fictícios para chave CPF/CNPJ e outra chave, sem dados bancários do destino. [G031, informação 2 de A](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=85) · [G101, informação 12 de B](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=100) · [Escritor A herdado](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L356-L379)

## Guias tributárias e complemento W

N1 é GPS, N2 DARF, N3 DARF Simples, N4 GARE-SP, N5 IPVA, N6 DPVAT, N7 licenciamento, N8 DARJ e N9 FGTS. Cada guia gera um registro do tipo N com os campos do complemento correspondente. W é uma linha adicional que pode acompanhar O ou N. A tabela agrupa os bancos cujos escritores herdam os mesmos métodos para essas operações.

| Bancos | N1 | N2 | N3 | N4 | N5 | N6 | N7 | N8 | N9 | W FGTS / W informativo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 Banco do Brasil | I | I | I | I ICMS, DR, ITCMD | I | I | I | I | F | H / F |
| 341 Itaú | I | I | I | I ICMS | I | I | I | I histórico | I | — / I GARE-SP ICMS |
| 748 Sicredi | I | I | I | F | F | F | F | I histórico, por opção | F | H / F |
| 033 Santander, 237 Bradesco, 756 Sicoob | H | H | H | F | F | F | F | H | F | P / F |
| 041 Banrisul, 077 Inter, 085 CECRED/Ailos, 104 Caixa, 133 Cresol, 136 Unicred, 269 HSBC, 422 Safra | H | H | H | F | F | F | F | H | F | H / F |

- **N4.** O N4 genérico e o do Sicredi obtêm o indicador de `idTributo`. A enumeração omite GARE 22/23/24. O adaptador BB serializa os três tipos pela modalidade informada. O Itaú aceita GARE ICMS. [Conversão do indicador em Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L963-L969) · [Implementação BB](../src/pagfor/banco_do_brasil.py) · [Testes tributários Itaú](../tests/test_pagfor_itau_tributos.py)
- **N5–N7.** O escritor genérico e o do Sicredi somam 110 posições da parte comum, 119 do complemento e 10 finais, totalizando 239. A remessa exige 240. BB e Itaú têm implementações específicas. **N8 Sicredi** exige `historical_taxes=True` para habilitar DARJ. **N9.** A base e o Sicredi gravam 120 espaços no lugar dos dados do FGTS. O Itaú tem escritor próprio. [Base N4–N9](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L762-L929) · [Escritor Sicredi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L510-L674) · [Testes tributários Sicredi](../tests/test_pagfor_sicredi_tributos.py)
- **W genérico.** O ramo FGTS soma 240 posições (16 + 160 + 52 + 12). No ramo informativo, o escritor substitui as 52 posições do bloco FGTS por 50 espaços, o que produz 238 posições. Bradesco, Santander e Sicoob têm guias de FGTS com indicação de O + W documentada no README. O Python cobre apenas o O isolado nesses bancos. [Base O/W](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L1020) · [Convênios e fontes bancárias](../README.md)
- **W Itaú.** Na GARE-SP ICMS, o campo `GareSpPayment.receipt_messages` acrescenta um W com até quatro mensagens nas posições 17–176. O registro repete o sequencial do N4, conta como linha nos trailers e mantém os valores da guia. O manual restringe esse complemento à impressão na GARE. A arrecadação utiliza O e o FGTS utiliza N9. [Manual SISPAG, p. 40](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=40) · [Escritor W Itaú](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L946-L979) · [Testes da remessa](../tests/test_pagfor_itau_tributos.py)

### Complemento W da arrecadação no Banco do Brasil

O gerador Python do BB emite O isolado. Para FGTS, o manual do banco exclui o convênio FEBRABAN `0181` do pagamento por arquivo. Para `0182`, a regra geral G029 exige O + W nas receitas de parcelamento `327`, `337` e `345`. A aceitação dessas receitas pelo BB no convênio da empresa segue sem confirmação. O código de convênio da arrecadação identifica a guia e tem finalidade diferente de `Company.agreement_code`, que identifica o acordo da empresa com o banco. [Manual BB, páginas 24–26](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=25) · [FEBRABAN, G029, nota 3](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=176)

| Dados para gerar O + W | Cobertura do modelo Python |
| --- | --- |
| O, código de barras, concessionária, vencimento, data, valor e referências | `ConcessionPayment` contém esses campos. `FGTSPayment` carece da concessionária e do vencimento. |
| W, posições 15–176 | Faltam o sequencial do complemento, o indicador de uso das duas informações e os dois textos de até 80 posições associados ao pagamento. |
| W de FGTS, posições 177–227 | O tributo é `01`. `FGTSPayment` já contém receita, tipo e número de inscrição do contribuinte, identificador FGTS, lacre e DV. Falta associar esses dados à arrecadação O e identificar o convênio da guia. |

O escritor BB chama a rotina W genérica após O. Essa rotina deixa em branco as posições de ocorrência e, no W informativo, produz 238 posições. O manual BB especifica 240 posições e dez zeros finais na remessa. Uma implementação precisa contar cada W como detalhe físico e somar o valor do pagamento apenas no O. [Escritor BB](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L710-L749) · [Escritor W genérico](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L974-L1020) · [Modelos Python](../src/pagfor/models.py)

O BB gera inclusão e exclusão de agendamentos para boletos J/J52 de outros bancos (forma 31) e os tributos N1–N8 implementados. O número atribuído pelo banco ocupa 38–57 em N e 203–222 em J. O J52 conserva o sequencial físico próprio e a identificação `52`. A homologação de exclusões depende do convênio. [Manual BB, páginas 13–15](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=13) · [Escritor J/J52 em Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L371-L461)

## Ordem de implementação

1. Completar o B opcional de conta do BB. A inclusão e a exclusão de agendamentos de arrecadação com O isolado aguardam homologação por convênio. [Escritor BB](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L710-L749) · [Manual do BB](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24)
2. Reaproveitar o serializador de J53 da Ailos nos bancos que herdam J conforme se confirmar a exigência de DDA, a identidade do agregador e o sequenciamento. Para O + W de FGTS, validar agência arrecadadora, convênio e modalidade com o manual de cada banco, e testar sequenciais, quantidades e somas do lote.
3. Nos perfis marcados H, obter manual do convênio ou remessa aceita e anonimizada antes de escolher versões e formas. Para O, a Cresol diferencia 11/012 de 13/000, a Unicred tem divergência de cabeçalho e a Ailos recebe serviço e forma do chamador. O Safra também herda O. Nos itens F, conferir com o manual os campos faltantes e usar arquivos de referência em testes posicionais. [Pendências por banco](../README.md)
