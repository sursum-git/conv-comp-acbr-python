# Componentes fiscais

Pacote Python 3.12 ou superior para gerar arquivos de EFD ICMS/IPI, remessas de pagamento PagFor e EDI PROCEDA.

`efd_fiscal` gera o TXT da EFD ICMS/IPI. O exemplo inclui documentos de entrada e saída, apuração e inventário.

`pagfor` gera remessas CNAB 240 para Banco do Brasil, Banco Inter, Banrisul, Bradesco, Caixa, CECRED (Ailos), Cresol, HSBC, Itaú, Safra, Santander, Sicoob, Sicredi e Unicred Cooperativa. Por padrão, cada arquivo tem um lote; os adaptadores também oferecem arquivos multilote por `generate_batches(...)`. O HSBC usa perfil legado, cuja disponibilidade atual precisa ser confirmada.

Para selecionar o gerador pelo código do banco, use `get_pagfor_generator`. [Exemplo e configuração](docs/pagfor-selecao-banco.md)

Para selecionar um leitor de retorno misto pelo banco, use `get_pagfor_mixed_return_reader`. [Perfis e limites](docs/pagfor-selecao-retorno.md)

`edi_proceda` lê e gera CONEMB 3.1 em largura fixa, independente de Odoo. Consulte o [guia de integração e perfis](docs/edi-proceda-conemb31.md) antes de habilitar um parceiro EDI.

## Rastreabilidade

O [Project de conversão](https://github.com/users/sursum-git/projects/3) e o [guia de rastreabilidade](docs/traceability.md) ligam cada capacidade ao contexto, às decisões, aos commits e à validação.

Consulte a [matriz de cobertura do PagFor](docs/pagfor-cobertura.md) para identificar as operações disponíveis por banco, a revisão Delphi comparada e as pendências de conversão e homologação.

Os retornos mistos expõem o cabeçalho original em `raw_header`; `extract_return_file_header` extrai a inscrição e, quando disponível, a sequência do arquivo para conferência pela integração. [Uso e limites](docs/pagfor-cabecalho-retorno.md)

Banco do Brasil, Bradesco, Caixa, Itaú, Santander e Sicoob aceitam endereço opcional da empresa nos cabeçalhos de lote; também há mensagem nos perfis indicados. Consulte as opções e os limites de cada banco: [Banco do Brasil](docs/pagfor-bb-cabecalho-lote.md), [Bradesco](docs/pagfor-bradesco-cabecalho-lote.md), [Caixa](docs/pagfor-caixa-cabecalho-lote.md), [Itaú](docs/pagfor-itau-endereco-lote.md), [Santander](docs/pagfor-santander-header-lote.md) e [Sicoob](docs/pagfor-sicoob-cabecalho-lote.md).

O [guia CONEMB 3.1](docs/edi-proceda-conemb31.md) registra o escopo convertido do ACBrEDIConhectos, os perfis de compatibilidade e as limitações que exigem amostra homologada.

## Identificação alternativa em DARF

BB, Banrisul, Bradesco e Santander aceitam `DarfContributorPayment` para informar NIT/PIS/PASEP, CEI, NB, título, DEBCAD ou referência em DARF N2 e N3. Deixe `taxpayer_tax_id` vazio na guia interna e informe um identificador numérico não zerado de até 14 dígitos. No Bradesco, GPS N1 também aceita esses tipos diretamente em `GpsPayment`. A N3 do Santander é um perfil de compatibilidade ACBr e precisa de confirmação pelo banco.

Nos retornos, Banrisul, Bradesco e Santander mantêm essas identificações para conferência, sem baixa automática. No BB, NIT e CEI conservam as regras de baixa existentes. Os formatos e a aceitação dependem de homologação com o convênio. Consulte os guias de [BB](docs/pagfor-bb-darf-contribuinte.md), [Banrisul](docs/pagfor-banrisul-darf-contribuinte.md), [Bradesco](docs/pagfor-bradesco-contribuinte.md) e [Santander](docs/pagfor-santander-darf-contribuinte.md).

As ocorrências dos retornos podem ser consultadas com `describe_occurrences`,
usando os perfis explícitos do ACBr. [Exemplo e limitações](docs/pagfor-descricao-ocorrencias.md).

## CNPJ alfanumérico no PagFor

No BB, Banrisul, Bradesco, Itaú, Santander, Caixa, Sicoob e Sicredi, GPS, DARF e DARF Simples aceitam CNPJ alfanumérico do contribuinte com `tax_profile="acbr_compatibility"`. Os campos seguem o ACBr e precisam de homologação com o banco; a baixa do retorno permanece manual. [BB](docs/pagfor-bb-cnpj-alfanumerico.md) · [Banrisul](docs/pagfor-banrisul-cnpj-alfanumerico.md) · [Bradesco](docs/pagfor-bradesco-cnpj-alfanumerico.md) · [Itaú](docs/pagfor-itau-cnpj-alfanumerico-tributos.md) · [Santander](docs/pagfor-santander-cnpj-alfanumerico.md) · [Caixa](docs/pagfor-caixa-cnpj-alfanumerico.md) · [Sicoob](docs/pagfor-sicoob-cnpj-alfanumerico.md) · [Sicredi](docs/pagfor-sicredi-cnpj-alfanumerico.md)

Os fluxos revisados aceitam CNPJ sem pontuação, com letras maiúsculas ou números nas 12 primeiras posições e dois dígitos numéricos ao final. A biblioteca verifica o formato nesses campos, mas não os dígitos verificadores. A alteração acompanha os escritores ACBr recentes e precisa ser homologada com cada banco.

O suporte abrange remessas convencionais em conta e J52 de boleto de BB, Caixa, Itaú, Bradesco, Santander, Sicoob e Sicredi nos perfis atuais. No BB, para favorecido em conta com CNPJ com letras, envie um B: use `bb_conventional_b=True`, `AcbrSupplierSegmentBPayment` com B explícito ou a câmara 988, que gera B automaticamente. O perfil atual de conta/Pix Sicredi `089/045` também aceita o formato nos campos revisados. O J53 de DDA no Bradesco e no Sicoob também aceita o formato. Outros perfis J53, guias e modalidades podem exigir documento numérico.

No Bradesco, o QR Pix também aceita CNPJ alfanumérico da empresa, do pagador e do beneficiário no J52. A chave Pix é validada separadamente, e a aceitação depende de homologação. [Detalhes](docs/pagfor-bradesco-pix-cnpj-alfanumerico.md)

Os cabeçalhos de Sicoob, Santander e do perfil atual Sicredi são compartilhados entre modalidades. A emissão com CNPJ alfanumérico de origem em outras modalidades ainda não foi verificada nem homologada. No BB, lotes com J52 Pix continuam exigindo documento numérico na origem.

Documentos com letras recebidos nos campos revisados ficam para conferência, sem baixa automática. Como alguns retornos podem omitir a identificação, use `require_identification=True` nos leitores BB, Itaú e Santander de conta, boleto ou retorno misto, e nos leitores Bradesco de conta ou retorno misto. A opção exige identificação no retorno, mas não compara os dados com a remessa nem valida os dígitos verificadores: essa conciliação continua a cargo da integração. O padrão sem a opção mantém o comportamento anterior.

Nos perfis `tax_profile="acbr_compatibility"` de CECRED/Ailos, Cresol, Safra, Unicred, HSBC e Inter, o CNPJ do contribuinte também aceita letras em GPS, DARF e DARF Simples. A inscrição da empresa no cabeçalho mantém suas regras anteriores. Os dígitos verificadores não são validados e o aceite depende de homologação bancária. [Testes](tests/test_pagfor_acbr_federal_cnpj_alpha.py)

Os boletos convencionais de CECRED/Ailos, Cresol, Safra, Inter legado, Unicred e Sicredi legado também aceitam CNPJ alfanumérico nos participantes de J52 e no vínculo J53. Pix e cabeçalhos mantêm as regras anteriores; confirme a aceitação com cada banco. [Testes](tests/test_pagfor_legacy_boleto_cnpj_alpha.py)

Nas guias GARE-SP e veiculares, a opção alfanumérica alcança os perfis genéricos ACBr de CECRED/Ailos, Cresol, Safra, Unicred, HSBC, Inter, Sicoob e Banrisul; na Caixa, alcança o perfil veicular. Para DARJ, alcança os bancos que oferecem `darj_profile="acbr_compatibility"`. Os perfis nativos mantêm suas validações, e a homologação continua necessária. [Testes](tests/test_pagfor_acbr_extra_cnpj_alpha.py)

## Informações no segmento W

`AcbrInformativeWGenerator` acrescenta informações W, no formato do ACBr, a pagamentos de arrecadação O e guias N simples de inclusão. No Bradesco, O/N também pode ser seguido do segmento 5. O adaptador atende Bradesco, Caixa, CECRED/Ailos, Cresol, Safra, HSBC, Santander, Sicoob, Banrisul, Unicred `042`, Inter legado `103` e Sicredi legado `082`. Os perfis atuais Inter `107`, Sicredi `089` e Unimed Unicred `046` não são aceitos. As informações são associadas a cada pagamento por posição, e o total financeiro permanece inalterado. Consulte o [exemplo de uso](examples/generate_pagfor_acbr_w.py).

A aceitação do W depende de homologação com cada banco. Para os perfis legados, `parse_inter_legacy_concession_return` e `parse_sicredi_legacy_concession_return` leem arrecadação O e preservam W, 5 e Z para conferência, sem baixa automática. O Nosso Número é preservado nas 20 posições da remessa; o leitor Delphi extrai 15. Os retornos reais ainda não foram homologados. Os leitores Caixa tributário e misto aceitam W em N com `acbr_w_compatibility=True`, para conferência; a disponibilidade de leitura deve ser verificada para cada banco e modalidade.

## Vínculo DDA em remessas de boletos

Os geradores de Bradesco, CECRED/Ailos, Cresol, Inter, Safra, Sicoob, Sicredi e Unicred Cooperativa emitem J53 na inclusão de boletos convencionais. Use `BoletoPayment.dda_linked=True` em cada título vinculado e chame `generate(remittance)`. Para vincular todos os títulos do lote, chame `generate(remittance, dda=True)`. As duas opções exigem booleanos e têm `False` como padrão.

No Sicredi, esse vínculo está disponível somente no perfil legado `082/042`; o perfil atual `089/040` rejeita J53 até haver especificação confirmada.

Cada título selecionado recebe um J53 logo após seu J52. O pagador final é a empresa da remessa e o agregador é `BoletoPayment.payer`. O J53 conta como um detalhe físico e o valor do boleto entra uma única vez no total. O gerador rejeita o pedido de vínculo em QR Pix, em outras modalidades e na manutenção de agendamentos Bradesco. Antes de produção, habilite o serviço e homologue a remessa com o banco para cada convênio.

Nos bancos BB, Caixa, Itaú, Santander, Banrisul e HSBC, as rotas de boleto não geram J53; `dda_linked=True` é rejeitado com diagnóstico, em vez de ser ignorado. [Testes](tests/test_pagfor_unsupported_dda.py)

## Retenções genéricas ACBr no segmento C

CECRED/Ailos, Cresol e Safra aceitam `AcbrSupplierSegmentCPayment` para anexar uma tupla não vazia de `Cnab240Retention` a um pagamento em conta. O gerador grava `A → B* → C*`, com sequência física crescente; cada C preserva IR, ISS, IOF, deduções, acréscimos, conta substituta, INSS e conta creditada. O total financeiro continua sendo somente o valor de A, mas cada C entra nas contagens dos trailers. Cresol e Safra também permitem envolver um `AcbrSupplierSegmentBPayment` antes do wrapper C; CECRED aceita seu próprio wrapper de segmento B.

```python
from decimal import Decimal
from pagfor import AcbrSupplierSegmentCPayment, Cnab240Retention

pagamento = AcbrSupplierSegmentCPayment(
    payment=conta_a_pagar,
    retentions=(Cnab240Retention(income_tax=Decimal("12.34")),),
)
```

O recurso reproduz o segmento C herdado do ACBr nos perfis `085/088/045`, `133/087/045` e `422/103/000`. Ele não confirma o aceite bancário: valide a remessa com o convênio antes de produção. Pix, boleto, arrecadação, tributos e cancelamento não aceitam esse wrapper.

## PagFor Banco do Brasil

**FGTS Digital por Pix.** A remessa e a exclusão estrutural aceitam QR Code dinâmico de FGTS Digital na forma `47`. O retorno fica para conferência, sem baixa automática. O leiaute consultado restringe essa modalidade ao FGTS Digital; confirme o convênio com o banco. [Como usar e limites](docs/pagfor-bb-fgts-pix.md)

`BBTaxSegmentBPayment` acrescenta complementos B às guias tributárias N1–N8 no perfil ACBr. O retorno com B permanece para conferência. [Uso e limites](docs/pagfor-bb-tributos-segmento-b.md)

`BBAccountMessagePayment` informa uma mensagem no segmento A de pagamentos em conta; o retorno preserva as posições recebidas em `raw_information`. [Uso e limites](docs/pagfor-bb-mensagem-conta.md)

Para a exclusão estrutural de FGTS, forneça uma nova remessa com NSA posterior e os dados originais a `generate_fgts_cancellation`. A composição O/W1, a identificação da guia e os totais ainda precisam ser homologados com o banco.

Em boletos com Pix, `sacador_avalista` não pode ser informado: os dados Pix ocupam o mesmo complemento J52. A combinação é recusada para evitar perda de informação.

Para crédito em poupança do próprio BB, informe `account_type="03"`, banco `001` e câmara `"000"`, em lote separado. Conta de pagamento e poupança em outro banco ainda não são representadas nessa rota e são rejeitadas. Homologue o convênio antes de produção. [Manual BB, segmento A](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9)

**Folha de pagamento.** Use `PagForGenerator().generate_payroll(remessa)` para crédito interno em conta corrente (`01`) ou poupança (`05`), em lotes separados e com câmara `000`. Em `generate_batches`, `payroll_batches=(2,)` identifica o segundo lote como folha; esses índices começam em 1 e não podem ser combinados com as opções de cancelamento. O segmento B é opcional na biblioteca: informe `bb_conventional_b=True` para enviar nele o CPF/CNPJ do favorecido; sem B, o documento não é incluído no arquivo. Confirme as exigências de identificação, vínculo e B com o convênio. `parse_bb_payroll_return(conteudo)` e `parse_bb_return(conteudo)` leem o retorno de folha para conferência, sem baixa automática. Homologue remessa e retorno antes de produção. [Manual BB, serviço 30](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=5)

Para solicitar exclusão de folha, envie `BBAccountScheduleCancellation(pagamento_original)` a `generate_payroll_cancellation(remessa)`; no multilote, use `payroll_cancellation_batches` com os índices correspondentes. O arquivo preserva os dados e valores originais e usa A `999`, com B opcional. A chave específica e os totais para exclusão de folha precisam de confirmação e homologação no BB; confira também referências duplicadas entre instruções e lotes, pois a API não as verifica. [Manual BB, segmento A](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9) · [Testes](tests/test_pagfor_bb_payroll.py)

**Arquivo com vários lotes.** Use `PagForGenerator().generate_batches((remessa_a, remessa_b))` para reunir lotes compatíveis no mesmo arquivo. As remessas precisam compartilhar empresa, sequência, data/hora, ambiente e cabeçalho. Pix e modalidades com cabeçalhos diferentes são rejeitados no mesmo arquivo. As opções `cancel_concessions` e `cancel_scheduled` valem para todos os lotes da chamada; cada lote deve aceitar a opção selecionada. O limite é de 9.998 lotes e 999.999 registros físicos por arquivo; um erro impede a geração parcial. Homologue as combinações com o banco. [Manual BB](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=29)

**Retorno com vários lotes.** Use `parse_bb_return(conteudo_em_bytes)` para ler lotes de conta, boleto, arrecadação e tributos na ordem do arquivo. Os leitores existentes continuam disponíveis por modalidade. Referências e comprovantes duplicados entre modalidades impedem a baixa dos lançamentos envolvidos. Quando o retorno traz o marcador J, conta e tributos permanecem para conferência; o retorno Pix forma `45` é lido para conferência, sem baixa automática. No Pix, `raw_b_complements` preserva todos os segmentos B recebidos em ordem, e `raw_b` mantém o último. A homologação com arquivos reais continua necessária.

| Pagamento | Leiaute |
| --- | --- |
| Crédito em conta | Segmento A, B convencional opcional e C de retenções opcional |
| Crédito em poupança BB | Forma `05`, segmento A com indicador `11` nas posições 178–179; lote separado |
| Transferência Pix por chave | Serviço `20`, forma `45`, segmentos A e B |
| Boleto de outro banco | Serviço `98`, forma `31`, segmentos J e J52 |
| Conta de concessionária ou tributo com código de barras | Serviço `98`, forma `11`, um segmento O por pagamento |
| FGTS Caixa 0182 | Serviço `98`, forma `11`, O seguido de W1 por guia |
| DARF comum | Serviço `98`, forma `16`, um registro N com complemento N2 por guia |
| GPS | Serviço `98`, forma `17`, um registro N com complemento N1 por guia |
| DARF Simples | Serviço `98`, forma `18`, um registro N com complemento N3 por guia |
| GARE-SP | Serviço `98`, formas `22` (ICMS), `23` (DR) e `24` (ITCMD), um registro N com complemento N4 por guia |
| DARJ do Rio de Janeiro | Serviço `98`, forma `21`, um registro N com complemento N8 por guia |
| IPVA | Serviço `98`, forma `25`, um registro N com complemento N5 por guia |
| DPVAT | Serviço `98`, forma `27`, um registro N com complemento N6 por guia |
| Licenciamento | Serviço `98`, forma `26`, um registro N com complemento N7 por guia |

Para incluir o B convencional nos pagamentos em conta do BB, informe `bb_conventional_b=True` no `AccountPayment`. A opção é opt-in, mantém a remessa anterior quando omitida ou `False` e serve para crédito interno (forma `01`), TED ou DOC (forma `03`). O gerador acrescenta B logo após A, com o CPF/CNPJ do favorecido e campos neutros; endereço, vencimento, valores auxiliares e múltiplos B não fazem parte desse contrato. A TED convencional pela câmara `018` só recebe B com essa opção.

**B com dados adicionais, perfil ACBr.** Envolva o pagamento em `AcbrSupplierSegmentBPayment(payment, (segmento_b, ...))` para enviar B com endereço, vencimento, valores e aviso, ou uma tupla vazia para manter o comportamento anterior. O CPF/CNPJ de cada B deve corresponder ao favorecido. O wrapper pode ser envolvido em `BBRetentionPayment` para emitir A/B*/C*. Se `bb_conventional_b=True`, o B neutro também é emitido. B rico e ISPB da câmara 988 não podem ser combinados. No retorno, B repetidos ficam em `raw_b_complements` e exigem conferência manual. Esta opção reproduz o escritor ACBr; o manual BB de 2020 indica que parte desses campos não é tratada, portanto homologue o convênio antes de usar. Exemplo: `python examples/generate_pagfor_bb_supplier_b.py bb_b.rem`. [Escritor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas) · [Manual BB 2020, segmento B](https://documentacao.senior.com.br/seniorxplatform/manual-do-usuario/erp/Resources/Images/financas/contas-pagar/pagamento-eletronico/BB%202020.pdf#page=11)

**Retenções no segmento C.** Envolva o `AccountPayment` em `BBRetentionPayment` e passe uma tupla não vazia de `Cnab240Retention`. Cada retenção gera um C após A/B, com IR, ISS, IOF, deduções, acréscimos, conta substituta e INSS; as posições 128–240 ficam em branco no leiaute BB. C conta como registro físico, mas o total financeiro permanece somente em A. `payment_account` não é aceito nessa variante. Pix, boleto, guia e cancelamento não aceitam esse wrapper.

```python
from decimal import Decimal
from pagfor import BBRetentionPayment, Cnab240Retention

pagamento_com_retencao = BBRetentionPayment(
    payment=pagamento_em_conta,
    retentions=(Cnab240Retention(income_tax=Decimal("12.34"), social_security=Decimal("5.67")),),
)
```

Para TED por ISPB, use um `AccountPayment` para banco de destino externo, com `transfer_method="TED"`, `clearing_house_code="988"`, finalidade de cinco dígitos em `transfer_code` e `ispb` de oito dígitos. O gerador preserva o B específico com ISPB. Não combine `bb_conventional_b=True` e `ispb` no mesmo pagamento. O B adicional conta como linha física, mas o valor continua contado uma vez; o lote aceita no máximo 99.999 detalhes físicos. O ACBr incrementa o sequencial de B, embora o exemplo público do BB de 2019 deixe 9–13 em branco. Homologue o convênio antes de produção. [Manual BB, segmento B](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=11) · [Escritor BB no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L233-L330)

Para selecionar a titularidade explicitamente, envolva o pagamento em `BBTedPayment(payment, "41")` para outro titular ou `BBTedPayment(payment, "43")` para a mesma titularidade. Esse perfil exige TED externa para conta corrente e câmara `018`; o documento do favorecido é comparado ao da empresa. Sem o wrapper, a forma anterior `03` é mantida. O wrapper também aceita B convencional, retenções e exclusão via `BBAccountScheduleCancellation`. Homologue as formas e os fluxos com o convênio. [Manual BB, formas de lançamento](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=5) · [Testes](tests/test_pagfor_bb_ted_form.py)

**Pix BB por dados bancários.** Use `PixTransferPayment` com `pix_key=None` e `Beneficiary` com `BankAccount`; informe `account_type` `01`, `02` ou `03`. No destino com COMPE, informe o código de três dígitos e omita `ispb`; sem COMPE, use banco `000` e ISPB de oito dígitos diferente de zero. Agência e conta vão no A, tipo de conta em B.128–129 e ISPB em B.233–240. A conta de pagamento usa as 12 posições da conta no A; `payment_account_number` de 20 posições não é representado e é rejeitado. Confirme especificamente a conta de pagamento e o uso de agência zerada com o convênio antes de enviar. A opção pode compartilhar lote com Pix por chave. O retorno permanece para conferência e a remessa segue o manual bancário, com homologação pendente. Exemplo: `python examples/generate_pagfor_bb_pix_banking.py pix_bb.rem`. [Particularidades BB, segmento B](https://documentacao.senior.com.br/seniorxplatform/manual-do-usuario/erp/Resources/Images/financas/contas-pagar/pagamento-eletronico/BB%202020.pdf#page=11)

Para transferir por chave, monte um lote de `PixTransferPayment` com `IdentifiedParty(nome, cpf_ou_cnpj)`. Informe telefone internacional, e-mail, CPF/CNPJ do favorecido ou chave aleatória em `pix_key`. A referência tem 20 dígitos. Em `12345678901200001234`, por exemplo, `123456` aparece no extrato do favorecido, `789012` identifica o débito do pagador em todo o lote e `00001234` volta para controle da empresa. O TXID opcional comporta 35 posições. Informe `ispb` com oito dígitos quando a instituição destinatária não tiver código de compensação. [Manual BB de junho de 2026, A Pix](https://www.bb.com.br/docs/portal/disem/PgtVer03BB.pdf#page=14) · [Campos da chave em B](https://www.bb.com.br/docs/portal/disem/PgtVer03BB.pdf#page=16)

Para arrecadação por código de barras, passe um lote exclusivo de `ConcessionPayment` com o código óptico de 44 dígitos iniciado por `8`, nome, vencimento, data de pagamento, valor e referência da empresa. O campo `our_number` é opcional. O gerador verifica o formato do código e grava a inclusão no leiaute `003`. Use essa modalidade para contas liquidadas apenas com O. Execute `python examples/generate_pagfor_banco_do_brasil.py --concessionaria agua_bb.rem` para gerar um arquivo de teste. [Manual do Banco do Brasil, páginas 8 e 24–27](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24)

**FGTS (O + W1).** Para guias FGTS, envie um lote exclusivo de `FGTSPayment` no arquivo/lote `003/C/98/11/003`. O código de barras precisa ter 44 dígitos, iniciar por `85` e identificar o convênio Caixa `0182`; aceite apenas as receitas `0327`, `0337` ou `0345`, também nas grafias curtas. Cada guia gera O seguido de W1, com sequenciais físicos próprios e ocorrências `0000000000` no W1; somente O compõe o total financeiro, portanto o limite é 49.999 guias. Informe CNPJ de 14 dígitos ou CEI de 12, identificador FGTS, lacre, DV, vencimento, data, valor e referência. `Company.agreement_code` é o convênio da empresa com o BB e não identifica o convênio Caixa da guia. O BB proíbe o convênio `0181` no arquivo. A exclusão estrutural está disponível em generate_fgts_cancellation; a combinação O/W1, a identificação e os totais exigem homologação. O retorno O/W*/Z preserva cada W integral em `raw_w_complements`; W19/01 também expõe sequência, receita, contribuinte, identificador FGTS, lacre, DV e ocorrências em `fgts_w1_complements`. Qualquer W impede baixa automática até homologação. Homologue o convênio e as receitas antes de produção. [Manual BB, O/W1/Z](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24) · [Cobertura e testes](docs/pagfor-cobertura.md#fgts-ow1-no-banco-do-brasil)

Para solicitar a exclusão de agendamentos, monte outra remessa com os dados originais das contas que deseja excluir e chame `PagForGenerator().generate(remessa, cancel_concessions=True)`. A opção vale para todo o lote e grava movimento `9` e instrução `99` em cada O. Ela aceita apenas `ConcessionPayment`, não `FGTSPayment`. O exemplo `python examples/generate_pagfor_banco_do_brasil.py --excluir-concessionaria exclusao_bb.rem` gera a exclusão da mesma conta fictícia. Confirme o processamento pelo retorno do BB. [Movimentos do segmento O](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24)

Para incluir boletos do BB (forma 30) ou de outros bancos (forma 31), use `BoletoPayment`; o banco no código de barras define a forma e cada forma exige lote separado. Para excluir agendamentos de boletos, tributos N1–N8 ou arrecadações O, use `PagForGenerator().generate(remessa, cancel_scheduled=True)`. Monte um lote homogêneo com os dados do agendamento original. Em cada boleto ou guia N, informe em `our_number` o identificador atribuído pelo BB ao agendamento (até 20 caracteres). O gerador preserva os zeros e a grafia do identificador. As formas de GARE-SP continuam separadas por tributo. J e N recebem `999` nas posições 15–17. O J52 mantém a posição 15 em branco, recebe `99` nas posições 16–17 e conserva os dados do complemento. Para boleto convencional com sacador/avalista, informe também `sacador_avalista` com nome e CPF/CNPJ. A confirmação da exclusão depende do retorno bancário. A opção também atende O isolado, mas rejeita FGTS O/W1. Homologue as formas e a exclusão no convênio antes de produção. [Manual BB, formas e segmentos](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=7)

**Títulos capturados BB, leiaute histórico.** `parse_bb_captured_titles_file(conteudo)` lê o arquivo de bloqueto eletrônico `030` com lote `I/03/00/010`, segmentos G e H opcional, e preserva os registros brutos. O indicador `total_matches` compara o total quando os títulos são em reais e há valores legíveis; caso contrário retorna `None`. O código de arquivo `1` indica a remessa histórica do banco ao sacado. Esta leitura serve apenas à conferência: o manual é de 2004 e não comprova o leiaute DDA atual ou aceite pelo convênio. Use `python examples/read_pagfor_bb_captured_titles.py arquivo.txt` e confirme o arquivo real com o banco. [Manual histórico BB, títulos capturados](https://help.foccoerp.com.br/assets/Programas/FoccoERP/Cadastros%20Auxiliares/Financeiro/Pagamento_Escritural_-_Banco_do_Brasil_-_CNAB240_-_V030.pdf#page=30)

**Depósito judicial BB.** Envolva o `AccountPayment` em `BBJudicialDepositPayment(payment, judicial_identifier)`. A remessa usa serviço `30`, forma `71` e informa o identificador judicial em A.178–217. São aceitas as câmaras documentadas `018` e `988` para TED, ou `700` para DOC histórico; na `988`, informe ISPB. Para excluir, use `cancel_scheduled=True` com os dados originais. `parse_bb_judicial_return` e `parse_bb_return` disponibilizam o retorno para conferência, sem baixa automática. A inclusão e a exclusão exigem homologação. [Manual BB, depósito judicial](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=10)

O manual apresenta divergências sobre o sequencial do B e o campo ISPB exigido pela câmara `988`. O gerador usa sequência física e informa o ISPB no B; confirme esse preenchimento na homologação.

**Informações complementares BB.** `BBPaymentWithComplementaryInformation(pagamento, informacoes)` acrescenta segmentos W a uma arrecadação O ou guia N1–N8. Cada `BBComplementaryInformation` recebe `usage="1"` ou `"2"` e até duas mensagens de 80 caracteres. O W conta no número de registros, mas não acrescenta valor ao lote. O uso em exclusões e o retorno exigem homologação; registros W recebidos ficam para conferência, sem baixa automática. [Manual BB, segmento W](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=25)

Para excluir um agendamento em conta, envolva o `AccountPayment` original em `BBAccountScheduleCancellation` e monte um lote exclusivo desse tipo. O A recebe `999`, preservando data, valor, referência, favorecido, câmara, finalidade e um B convencional ou de ISPB; o Nosso Número do A fica em branco. `cancel_scheduled=True` continua rejeitando `AccountPayment` simples. Esta é uma rota explícita de compatibilidade com o escritor ACBr, não uma confirmação de aceite: homologue a combinação de referências do seu convênio e confira a ocorrência `BF` no retorno antes de produção. [Manual BB, segmento A](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9) · [Escritor ACBr, segmento A](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas#L247-L275)

O gerador serializa IPVA (N5), DPVAT (N6) e licenciamento (N7) com base no escritor do ACBr. O manual público do BB marca os campos desses três complementos como “não tratado pelo BB”. A aceitação pelo banco de inclusões e exclusões dessas guias permanece sem confirmação. [Manual BB, páginas 20–22](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=20) · [Escritor do Banco do Brasil no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancodoBrasil.GravarTxtRemessa.pas)

Para ler a resposta do BB, passe o arquivo completo em bytes para `parse_bb_concession_return`. O leitor aceita um ou mais lotes de arrecadação C/98/11 formados por O, zero ou mais W e autenticação Z opcional. Confere registros de 240 bytes, ordem/sequenciais físicos e contagens dos trailers. Uma estrutura inválida ou um lote de outro serviço gera `ValueError`. [Manual BB, segmentos O, W e Z](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=24)

```python
from pathlib import Path
from pagfor import parse_bb_concession_return

retorno = parse_bb_concession_return(Path("arrecadacao.ret").read_bytes())
for lote in retorno.batches:
    for conta in lote.payments:
        print(retorno.kind, conta.payer_reference, conta.our_number, conta.occurrences)
        if conta.is_settled:
            print("Liquidado", conta.payment_amount, conta.payment_date)
        if conta.authentication:
            print(conta.authentication.legal_authentication, conta.authentication.bank_protocol)
```

`kind` identifica a fase pelo cabeçalho, inclusive quando o BB sobrescreve a posição 191 com `J`. Na prévia, `is_settled` é sempre falso. O indicador só confirma uma inclusão (`movement="000"`) no processamento com data de pagamento válida, valor positivo e ocorrências de efetivação `00` ou `03` no O. A identificação de produção exige dois espaços nas posições 51–52 dos cabeçalhos de arquivo e de lote. Qualquer outro indicador permite a leitura, mas bloqueia a baixa automática. Ocorrências adicionais diferentes dessas no O, no lote ou no Z impedem a confirmação automática. W fica disponível em `raw_w_complements`; em W19/01, `fgts_w1_complements` também entrega sequência, receita, contribuinte, identificador FGTS, lacre, DV e ocorrências. Todo W continua bloqueando a baixa: a semântica financeira do FGTS depende de retorno homologado. Para conciliar uma exclusão, consulte o movimento `999` e a ocorrência `BF` (exclusão efetuada). A leitura mantém os zeros à esquerda nas referências e os códigos de ocorrência em pares. Datas ou valores inválidos na guia retornada ficam como `None`, permitindo consultar o motivo da rejeição. O arquivo deve conter ao menos um lote e cada lote deve conter ao menos um O. Arquivos sem pagamentos geram `ValueError`. Testes usam retornos sintéticos. [Identificação do retorno](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=4) · [Ocorrências do BB](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=30)

Para conciliar pagamentos em conta de fornecedores, use `parse_bb_account_return` com o arquivo completo. A função lê lotes C/20 nas formas 01, 03, 05, 41 e 43. Cada A traz as referências da empresa e do banco, o favorecido, a conta, a câmara, o movimento e as ocorrências. B acrescenta inscrição e ISPB; C legado preserva a conta de pagamento creditada e C estruturado fica em `payment.retentions`; `raw_c_complements` preserva todos os registros C completos. Dados inesperados nas posições reservadas do C legado impedem baixa automática; quando ele informa conta de pagamento, agência e conta de A devem estar zeradas. Z traz a autenticação. O leitor aceita C com sequencial físico, em branco ou repetido pelo ACBr. Um C estruturado mantém `is_settled=False` até retorno real homologado. Um arquivo com estrutura incompatível gera `ValueError`. [Manual do BB, páginas 5 e 9–12](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9)

```python
from pathlib import Path
from pagfor import parse_bb_account_return

retorno = parse_bb_account_return(Path("fornecedores.ret").read_bytes())
for lote in retorno.batches:
    for pagamento in lote.payments:
        if pagamento.is_settled:
            print(pagamento.payer_reference, pagamento.effective_date, pagamento.effective_amount)
```

`payment_date` e `payment_amount` são os dados agendados. `effective_date` e `effective_amount` vêm das posições 155–177 do A. O leitor só indica liquidação automática no processamento de produção de uma inclusão em reais, com ocorrências de confirmação (00 ou 03), datas válidas e valor efetivado positivo igual ao agendado. Ocorrências divergentes no lote ou no Z também impedem a baixa. Valores, movimentos e ocorrências continuam disponíveis para conciliação manual. A verificação usa arquivos sintéticos e a homologação bancária está pendente. [Segmento A e ocorrências](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=9)

**Retorno de boletos e tributos.** Use `parse_bb_boleto_return` para um arquivo de boletos BB ou de outros bancos (formas 30 e 31). Use `parse_bb_tax_return` para um arquivo de guias sem código de barras. Ambos recebem o conteúdo em bytes e verificam os lotes, o sequenciamento e as contagens. Cada lote precisa conter ao menos um pagamento da família escolhida. Uma estrutura inválida gera `ValueError`.

```python
from pathlib import Path
from pagfor import parse_bb_boleto_return, parse_bb_tax_return

boletos = parse_bb_boleto_return(Path("boletos.ret").read_bytes())
tributos = parse_bb_tax_return(Path("tributos.ret").read_bytes())
for arquivo in (boletos, tributos):
    for lote in arquivo.batches:
        for item in lote.payments:
            print(item.payer_reference, item.our_number, item.payment_amount, item.occurrences, item.is_settled)
```

Em J e N, `payment_date` e `payment_amount` vêm do detalhe bancário. `is_settled` exige processamento em produção, inclusão `000`, data válida, valor positivo e ocorrência `00` ou `03`, sem divergência nas ocorrências de lote ou do Z opcional. O movimento `999` com ocorrência `BF` confirma exclusão. O boleto também exige moeda `09` e código de barras numérico compatível com a forma do lote. O J52 convencional opcional expõe pagador, beneficiário e sacador/avalista. Se o trecho 132–240 tiver outro formato, fica disponível em `item.j52.raw_complement` para conciliação manual. [Manual BB, J e J52](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=13)

Para a baixa do boleto, o nome do beneficiário deve ser não vazio e imprimível, o vencimento deve ser válido e o valor nominal positivo, descontado o abatimento e somado o acréscimo, deve coincidir com o valor pago. Se houver J52, os nomes do pagador, beneficiário e eventual sacador devem ser não vazios e imprimíveis, e seus CPF/CNPJ devem ser válidos. Código de barras repetido em qualquer lote mantém os lançamentos para conferência. J52 e Z continuam opcionais; esses critérios são conservadores e não substituem a homologação do retorno com o banco.

No N, `raw_complement` preserva todas as 120 posições específicas da guia. Para GPS, DARF, DARF Simples, GARE-SP e DARJ, o leitor também identifica o código de receita e a inscrição do contribuinte. Para baixa nessas modalidades, a soma dos componentes financeiros deve coincidir com o valor total de N; divergências ficam para conferência. No DARF Simples, receita bruta e percentual não integram essa soma. O DARJ usa a forma 21 do cabeçalho. Nas formas 25–27 (IPVA, DPVAT e licenciamento), a decisão é sempre manual, pois o manual do BB marca os campos específicos como não tratados. Os testes de retorno são sintéticos e a homologação com o convênio está pendente. [Manual BB, N1–N8](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=15)

Para a baixa desses tributos, CPF e CNPJ nos tipos `02` e `01` exigem dígitos verificadores válidos; os demais tipos de inscrição são preservados. Datas e competências devem ser válidas para a modalidade, inclusive competência `13` na GPS. No DARJ, quando o campo de período/parcela não puder ser identificado como competência válida, o lançamento permanece para conferência.

Nos quatro leitores BB de conta, arrecadação, boleto e tributo, a baixa exige ao menos uma referência da empresa ou do banco com conteúdo diferente de zeros e espaços. Referências com caracteres de controle mantêm o lançamento para conferência. Uma referência, autenticação legal ou protocolo significativo repetido no arquivo mantém os lançamentos envolvidos com `is_settled=False`, mesmo entre lotes. Campos vazios ou compostos somente por zeros e espaços não participam da comparação de duplicidade. Essa regra conservadora não substitui a homologação do retorno com o banco.

Por critério conservador, a baixa também exige inscrição numérica da empresa estruturalmente válida e igual nos cabeçalhos do arquivo e do lote. Inscrições ausentes, alfanuméricas ou divergentes mantêm os pagamentos afetados para conferência, inclusive quando o convênio admitir filiais diferentes. Essa verificação não confere os dígitos da inscrição nem a compara com a empresa esperada pelo ERP.

Um boleto só pode indicar baixa quando os três primeiros dígitos do código de barras identificam um banco diferente de `000`, o quarto dígito identifica o real (`9`) e o dígito verificador geral é válido. Se o valor codificado nas posições 10–19 for positivo, deve coincidir com o valor nominal do segmento J; o valor efetivamente pago é conferido separadamente com descontos e acréscimos. Valor ou fator de vencimento zerado no código não impede a baixa por si só. No N, a baixa exige receita e documento numéricos diferentes de zero, tipo de inscrição previsto pelo leiaute e complemento compatível com a forma do lote. Em N1–N4, o leitor confere o código da forma, os campos numéricos e os espaços reservados. No DARF Simples, confere também a receita `6106`. No DARJ, confere a presença da inscrição estadual, a estrutura numérica dos campos seguintes, o vencimento e o período. Um detalhe com dados incompatíveis continua disponível para conferência com `is_settled=False`. [Manual BB, campos dos tributos](https://bb.com.br/docs/pub/emp/empl/dwn/PgtVer03BB.pdf#page=16)

Para incluir dados PIX no J52 de um boleto de outro banco, informe `pix_key` e `pix_txid` juntos no `BoletoPayment`. A chave aceita até 79 caracteres ASCII e o TXID, até 30. Ao omitir os dois campos, a remessa usa o J52 convencional. O retorno de transferências Pix na forma 45 pode ser lido para conferência, sem baixa automática. [Retorno Pix BB](docs/pagfor-bb-pix-retorno.md). A integração via API PIX e a geração de QR Code dinâmico estão fora do escopo.

Para gerar uma remessa de DARF comum, use um lote exclusivo de DARFs. Informe o código de receita, o CPF ou CNPJ do contribuinte, o período, a referência, as datas de vencimento e pagamento e os valores de principal, multa e juros no `DarfPayment`. O complemento N2 registra `01` para CNPJ ou `02` para CPF. O gerador soma os três valores no detalhe e acumula o total financeiro no trailer do lote. O trailer do arquivo informa as contagens de lotes e registros.

Para gerar uma remessa de GPS, use um lote exclusivo de guias GPS. Informe no `GpsPayment` o código de receita, o tipo, o número e o nome do contribuinte, a competência em `MMAAAA`, a data de pagamento, as referências e os valores do tributo, de outras entidades e da atualização monetária. O gerador soma os três valores no detalhe e acumula o total no trailer do lote.

O campo `contributor_type` aceita `CNPJ` (`01`), `CPF` (`02`), `NIT_PIS_PASEP` (`03`), `CEI` (`04`), `NB` (`06`), `TITLE` (título, `07`), `DEBCAD` (`08`) e `REFERENCE` (referência, `09`). Informe o `contributor_id` com até 14 dígitos. O gerador completa o campo com zeros à esquerda.

Para gerar uma remessa de DARF Simples, use um lote exclusivo de `DarfSimplesPayment`. Informe o nome e o CPF ou CNPJ do contribuinte, o período de apuração, a receita bruta, o percentual, os valores de principal, multa e juros, a data de pagamento, a referência do pagador e o nosso número. O cabeçalho do lote usa `9818` e o complemento N3 usa o código de receita fixo `6106`. O gerador soma principal, multa e juros no detalhe e acumula o total no trailer do lote.

A integração fornece os valores apurados do DARF Simples.

Para gerar uma remessa de DARJ do Rio de Janeiro, monte um `PaymentRemittance` com um lote exclusivo de `DarjPayment` e passe-o a `PagForGenerator().generate()`. Informe o código de receita, o nome e o CPF ou CNPJ do contribuinte, a inscrição estadual de oito dígitos, o documento de origem, o período ou parcela em `MMAAAA`, as datas de vencimento e pagamento, a referência do pagador e o nosso número. Informe também o principal, a atualização monetária, a mora e a multa em `Decimal`. O gerador soma os quatro valores no detalhe e acumula o total no trailer do lote.

A integração fornece os valores apurados do DARJ e dos acréscimos.

Para gerar uma remessa de IPVA, monte um `PaymentRemittance` com um lote exclusivo de `IpvaPayment` e passe-o a `PagForGenerator().generate()`. Informe o código de receita, o nome e o CPF ou CNPJ do contribuinte, o exercício, o RENAVAM, a UF, o código do município, a placa, a opção de pagamento, o novo RENAVAM, o valor em `Decimal`, a data de pagamento, a referência do pagador e o nosso número. O gerador usa o valor informado no detalhe e acumula o total no trailer do lote.

A apuração do IPVA, dos descontos, do vencimento e das parcelas fica a cargo da integração.

Para gerar uma remessa de DPVAT, monte um `PaymentRemittance` com um lote exclusivo de `DpvatPayment` e passe-o a `PagForGenerator().generate()`. Informe o código de receita, o nome e o CPF ou CNPJ do contribuinte, o exercício, o RENAVAM, a UF, o código do município, a placa, o novo RENAVAM, o valor em `Decimal`, a data de pagamento, a referência do pagador e o nosso número. O gerador preenche a opção de pagamento com `5`, usa o valor informado no detalhe e acumula o total no trailer do lote.

O cálculo do DPVAT e o licenciamento do veículo ficam a cargo da integração.

Para gerar uma remessa de licenciamento, monte um `PaymentRemittance` com um lote exclusivo de `LicensingPayment` e passe-o a `PagForGenerator().generate()`. Informe o código de receita, o nome e o CPF ou CNPJ do contribuinte, o exercício, o RENAVAM, a UF, o código do município, a placa, a opção de retirada (`withdrawal_option`), o novo RENAVAM, o valor em `Decimal`, a data de pagamento, a referência do pagador e o nosso número.

No complemento N7, o gerador grava a opção fixa de pagamento `5`, a opção de retirada de uma posição e o novo RENAVAM, nessa ordem. O valor informado vai para o detalhe e compõe o total no trailer do lote. O cálculo do valor fica a cargo da integração.

## PagFor Bradesco

**Retorno Pix.** O primeiro segmento B da forma `45` fica estruturado em `payment.pix`, incluindo chave, TXID, mensagem e ISPB; o conteúdo bruto é preservado e a baixa permanece manual. [Campos e limites](docs/pagfor-bradesco-retorno-pix.md)

Para incluir folha em arquivo multilote, informe `payroll_batches=(2,)` para selecionar o segundo lote. Os índices começam em 1; folha e Pix não compartilham arquivo, e o vínculo DDA não pode ser solicitado nessa combinação. Homologue os lotes com o convênio.

**Retorno com vários lotes.** Use `parse_bradesco_return(conteudo, production=True)` para ler conta, folha, boletos, arrecadação e tributos na ordem do arquivo. A tupla `batch_types` identifica a modalidade correspondente a cada lote, inclusive `account` e `payroll`. Comprovantes repetidos entre modalidades impedem a baixa dos itens envolvidos; arquivos que misturam Pix com outras modalidades permanecem para conferência. Captura DDA continua em `parse_bradesco_dda_return`. Homologue os retornos com o banco.

**Retorno de tributos sem código de barras.** Use `parse_bradesco_tax_return(conteudo_em_bytes, production=True)` para ler lotes de tributos Multipag `C/22` versão `012` em arquivo `089`. Cada pagamento em `resultado.batches[i].payments` traz as referências da empresa e do banco, as ocorrências, o comprovante Z e os campos específicos da guia em `payment.guide`. Informe produção apenas para arquivos recebidos pelo canal de produção do banco.

DARF, GPS e GARE-SP podem receber baixa quando a guia, o comprovante e os totais conferem. O período de apuração do DARF Simples tem descrições divergentes no manual e fica disponível como recebido para conferência. A homologação bancária está pendente. [Formas, campos e critérios de baixa](docs/pagfor-cobertura.md#retorno-de-tributos-no-bradesco)

**Retorno de arrecadação.** Use `parse_bradesco_concession_return(conteudo_em_bytes)` para ler contas e tributos com código de barras em arquivo Multipag `089`, lote `C/22/11` versão `012`. Em `resultado.batches[i].payments`, cada lançamento conserva as referências de 20 posições, as ocorrências, o valor e o comprovante Z quando presente. Para W1 de FGTS (`W19`, tributo `01`), `fgts_w1_complements` expõe receita, contribuinte, identificador FGTS, lacre, DV e ocorrências; todo W continua disponível em `raw_w_complements`.

Informe `production=True` ao receber o arquivo no canal de produção. A baixa automática exige inclusão com ocorrência `00` isolada, código de barras com valor efetivo em reais, identificadores, aviso de débito e comprovante compatíveis. FGTS dos convênios 0181/0182, inclusive W1 estruturado, os demais complementos W, B ou 5 e os comprovantes com informação OBB ficam para conferência; W nunca aciona baixa automática. A homologação com retorno real permanece pendente. [Campos e critérios da arrecadação Bradesco](docs/pagfor-cobertura.md#retorno-de-arrecadação-no-bradesco)

O Bradesco Multipag gera um arquivo CNAB 240 no leiaute `089`. Monte um `PaymentRemittance` com a conta de origem Bradesco (banco `237`) e pagamentos de uma única modalidade. Passe a remessa a `BradescoPagForGenerator().generate()`. Para pagamentos em conta, use `AccountPayment`: o lote usa a versão `045` e contém A/B. Os complementos C e 5 são restritos às formas `01` e `03`; a TED de mesma titularidade `43` usa somente A/B. Boleto externo convencional usa J/J52 na versão `040` e também pode receber o 5.

**Folha de pagamento.** Para crédito salarial interno, chame `BradescoPagForGenerator().generate_payroll(remessa)`. A remessa é exclusiva de `AccountPayment`: cada empregado precisa ser `Beneficiary` com CPF válido, conta corrente Bradesco (`237`, tipo ausente ou `"01"`) e câmara `"000"`. O arquivo é `237/089/C/30/01/045`, com A/B obrigatório por empregado, indicador de débito `01` e limite de 49.999 empregados. TED, DOC, Pix, poupança, conta de pagamento, retenções, segmento 5, manutenção não faz parte desta rota; a folha pode compor arquivos multilote por seleção explícita. Gere um arquivo estrutural de exemplo com `python examples/generate_pagfor_bradesco.py --folha folha.rem`; homologue obrigatoriamente o convênio de folha antes de produção. [Manual Multipag Bradesco v08](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf#page=23) · [Testes posicionais](tests/test_pagfor_bradesco_payroll.py)

**Manutenção de folha, perfil estrutural.** `generate_payroll_maintenance(remessa)` aceita `BradescoScheduleInstruction(pagamento_original, nosso_numero, acao)` para `cancel`, `block`, `unblock` ou `reschedule`. Em `generate_batches`, informe os números dos lotes em `payroll_maintenance_batches`. A saída usa A isolado e preserva o valor no total do lote. O manual Multipag geral prevê A isolado na manutenção, mas o manual específico de folha marca B como obrigatório sem esclarecer exceções. Confirme composição e totalização com o banco e homologue antes de usar. [Eventos Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=14) · [Manual de folha, segmento B](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/solucoes-integradas/outros/layout-de-arquivo/folha_pagamento_240_posicoes.pdf#page=4)

**Retorno de folha.** Use `parse_bradesco_payroll_return(conteudo_em_bytes, production=True)` para conferir arquivos `237/089/C/30/01/045`. O leitor preserva A obrigatório e os complementos B, C, 5 e Z quando presentes, com datas, valores, ocorrências e autenticação nas mesmas dataclasses do retorno em conta Bradesco. Ele valida envelope, perfil salarial, sequência física, trailers e total financeiro; `C/20` de fornecedor continua na API própria. Mesmo em produção, `payment.is_settled` fica sempre `False`: o retorno real homologado e a regra contratual de baixa salarial ainda precisam ser confirmados. [Cobertura e limites](docs/pagfor-cobertura.md#retorno-de-folha-bradesco-multipag) · [Testes](tests/test_pagfor_bradesco_payroll_return.py)

**Ordem de Pagamento à disposição.** Use `BradescoOrderPayment` para gerar um lote exclusivo `C/20/10/045`, com A e B. Informe explicitamente `clearing_house_code` e `destination_account`: esses campos são técnicos e contratuais da OP e são gravados em A sem o gerador inferir banco, agência, conta ou DVs. O B é sempre emitido; `address`, vencimento, valor nominal, ajustes, documento do favorecido, aviso e mensagem de retirada são opcionais. O segmento C não é emitido para OP; o segmento 5 é opcional. Para excluir, reagendar, bloquear ou desbloquear uma OP agendada, use BradescoScheduleInstruction com a OP original e o Nosso Número; as instruções geram somente A e exigem homologação. O limite é de 49.999 OPs por lote. O exemplo executável é `python examples/generate_pagfor_bradesco.py --op bradesco_op.rem`. Antes de produção, confirme o significado dos campos técnicos e homologue o convênio. [Manual Multipag Bradesco v08](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf) · [Writer Bradesco do ACBr](https://svn.code.sf.net/p/acbr/code/trunk2/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_bradesco_order_payment.py)

**Pagamento com autenticação.** `BradescoAuthenticatedPayment` oferece a forma `20` em perfil estrutural ACBr. Dados contratuais, inclusão e manutenção dependem de homologação; o retorno permanece para conferência. [Uso e limitações](docs/pagfor-bradesco-autenticacao.md)

**Cheque Bradesco.** `BradescoCheckPayment` recebe os mesmos dados da OP, com câmara `000`, e gera lote exclusivo `C/20/02/045`. O cheque e a OP também aceitam o wrapper `BradescoSegment5Payment`; o segmento C permanece indisponível. A manutenção usa `BradescoScheduleInstruction`, e o retorno da forma `02` fica para conferência. Os dados de banco, agência e conta para cheque dependem do convênio: confirme-os com o Bradesco e homologue inclusão, manutenção e retorno. [Manual Multipag, formas de lançamento](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=84)

Para compor até 9.998 lotes válidos no mesmo arquivo, use `BradescoPagForGenerator().generate_batches((remessa_a, remessa_b, ...))`. Empresa, sequência, data/hora e ambiente devem coincidir. O método preserva cada lote já validado, renumera somente os lotes e atualiza o trailer do arquivo; qualquer erro não retorna conteúdo parcial. Pix por transferência (45) e QR Pix (47) podem coexistir, mas o arquivo Pix deve ficar separado das demais modalidades. Os argumentos `dda`, `darj_profile="acbr_compatibility"` e `tax_profile="febraban_compatibility"` valem para todos os lotes; os dois perfis tributários exigem arquivos próprios. Homologue a combinação permitida pelo convênio Bradesco antes de produção. [Estrutura Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=8)

**B com dados adicionais, perfil ACBr.** Envolva o pagamento em `AcbrSupplierSegmentBPayment(payment, (segmento_b, ...))` para informar um ou mais B com endereço, vencimento, valores, documento e aviso. O CPF/CNPJ de cada B deve corresponder ao favorecido. A opção pode ser combinada com `BradescoRetentionPayment` e `BradescoSegment5Payment`; B rico não aceita ISPB ou manutenção. No retorno, os B são preservados em `raw_b_complements`; B repetido ou com dados adicionais mantém o pagamento para conferência. O formato segue o escritor ACBr: o manual Multipag apresenta descrições diferentes para o endereço em B, portanto confirme o leiaute e homologue o convênio. Exemplo: `python examples/generate_pagfor_bradesco_supplier_b.py bradesco_b.rem`. [Manual Multipag, G101](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=99)

**Retenções no segmento C.** Envolva um `AccountPayment` em `BradescoRetentionPayment` e informe uma tupla não vazia de `Cnab240Retention`. Cada retenção gera um C após o B do pagamento. Os campos disponíveis são `income_tax`, `service_tax`, `financial_operations_tax`, `other_deductions`, `other_additions`, `social_security`, `substitute_account` e `payment_account`. Os valores são `Decimal` em reais; a classe não calcula líquido nem presume que retenções e acréscimos fechem com o valor de A. No retorno, `additional_data` contém o primeiro C, enquanto `additional_data_items` e `raw_c_complements` preservam todos; qualquer C exige conferência, sem baixa automática.

```python
from decimal import Decimal
from pagfor import BradescoRetentionPayment, Cnab240Retention

pagamento_com_retencao = BradescoRetentionPayment(
    payment=pagamento_em_conta,
    retentions=(Cnab240Retention(income_tax=Decimal("1.23"), social_security=Decimal("3.00")),),
)
```

O C entra na quantidade física do lote, mas o total financeiro conta somente A. O limite é 99.999 detalhes físicos (A, B e C); a biblioteca não divide automaticamente a remessa. Retenções são exclusivas de inclusão em conta nas formas `01` e `03`: Pix, boleto, tributos, manutenção e crédito em poupança `05` são rejeitados. A conta substituta pode ser omitida; nesse caso os campos correspondentes ficam neutros. O ACBr genérico mantém o sequencial do B no C, mas esta implementação numera cada linha física de forma crescente para preservar a integridade CNAB. Homologue obrigatoriamente o arquivo e essa divergência com o convênio Bradesco antes de produção. [Writer C genérico do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_bradesco.py)

**Complemento Segmento 5.** Envolva um pagamento elegível em `BradescoSegment5Payment(payment, BradescoSegment5(...))`. A remessa aceita crédito em conta nas formas `01` e `03`, inclusive um `BradescoRetentionPayment`; boleto convencional nas formas `30` e `31`; arrecadação O, FGTS O/W1 e guias GPS, DARF, DARF Simples e GARE-SP N1–N4. A linha 5 vem depois de A/B/C, depois de J/J52/J53 quando houver vínculo DDA, ou após O/N e seus W. Ela conta no limite físico do lote, mas não altera o valor financeiro do trailer.

```python
from pagfor import BradescoSegment5, BradescoSegment5Payment

pagamento_com_segmento_5 = BradescoSegment5Payment(
    payment=pagamento_em_conta,
    segment_5=BradescoSegment5(
        document_type=1,
        document_number="NF-123",
    ),
)
```

Preencha ao menos um campo do complemento: lista e horário de débito, códigos de entrada/extrato, uso da empresa, dados do documento ou dados tributários. Os campos judiciais são exclusivos de TED com `transfer_code="00100"`; `judicial_pis_pasep` deve ser numérico e é serializado em 15 posições. Pix, combinação do segmento B tributário com 5, manutenção de agendamento e o perfil DARJ são rejeitados. W informativo adicional em FGTS também é rejeitado. As combinações J53/5, O/N/W/5 e FGTS O/W1/5 precisam de homologação do convênio. [Segmento 5 Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=21) · [Testes posicionais](tests/test_pagfor_bradesco.py)

`BradescoTaxSegment5Data` permite informar dados tributários no segmento 5 de GARE-SP. O perfil explícito `acbr_compatibility` também oferece a estrutura para GPS, DARF e guias veiculares; o aceite dessas combinações na remessa precisa de confirmação e homologação. [Uso e limites](docs/pagfor-bradesco-segmento5-sefaz.md)

**Segmento B tributário.** Para complementar uma guia GPS, DARF, DARF Simples ou GARE-SP, envolva-a em `BradescoTaxSegmentBPayment` com uma tupla não vazia de `BradescoTaxSegmentB`. Cada B vem logo após o N correspondente, recebe sequência física própria e entra nos trailers, mas não altera o valor financeiro da guia. O limite do lote é 99.999 detalhes físicos, sem divisão automática.

```python
from datetime import date
from decimal import Decimal
from pagfor import BradescoTaxSegmentB, BradescoTaxSegmentBPayment, PostalAddress

guia_com_endereco = BradescoTaxSegmentBPayment(
    payment=guia_gps,
    segments_b=(BradescoTaxSegmentB(
        tax_id="12345678000195",
        address=PostalAddress("Rua Exemplo", "42", "Fortaleza", "60000000", "CE"),
        due_date=date(2026, 12, 20),
        amount=Decimal("123.45"),
        document_code="DOC-42",
    ),),
)
```

Além do endereço, o B aceita abatimento, desconto, juros, multa, aviso e unidade gestora; os valores auxiliares são `Decimal` e começam em zero. O mesmo wrapper também aceita IPVA, DPVAT e licenciamento com `tax_profile="febraban_compatibility"`, e DARJ com `darj_profile="acbr_compatibility"`. A inclusão segue os formatos dos respectivos perfis. O retorno tributário preserva todos os segmentos B em `raw_b_complements`, mantém o primeiro em `raw_b_complement` e deixa essas guias para conferência. Manutenção com B e os demais tipos de pagamento são rejeitados. A estrutura segue o escritor ACBr, mas o aceite depende de homologação do convênio Bradesco. [Escritor B tributário ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_bradesco_compat_tax_segment_b.py)

**Excluir, reagendar, bloquear ou liberar.** Use o pagamento da remessa original e o Nosso Número que o Bradesco atribuiu no retorno. A manutenção cobre crédito em conta (01), TED ou DOC histórico (03) e boletos convencionais (30/31). Monte um lote exclusivo de comandos da mesma modalidade, com uma instrução por Nosso Número. O cancelamento conserva a data original. No reagendamento, informe a nova data.

```python
from dataclasses import replace
from datetime import date
from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction

comando = BradescoScheduleInstruction(
    original_payment=pagamento_original,
    our_number=nosso_numero_do_retorno,
    action="reschedule",
    new_payment_date=date(2027, 1, 4),
)
resultado = BradescoPagForGenerator().generate(replace(nova_remessa, payments=(comando,)))
```

Para excluir, use `action="cancel"` e omita `new_payment_date`. Para bloquear, use `action="block"`, que grava `510`; para liberar um agendamento bloqueado, use `action="unblock"`, que grava `511`. As duas ações não aceitam `new_payment_date` e se aplicam a `AccountPayment`, `BradescoOrderPayment` e `BoletoPayment` convencionais. Pix e FGTS não aceitam nenhuma manutenção. A arrecadação O e os tributos N não aceitam `510`/`511`. Os tributos N1–N4 também admitem reagendamento estrutural mediante perfil ACBr explícito e homologação. Cada instrução gera o segmento principal correspondente, preserva os demais dados do pagamento original e soma os valores originais no trailer. O arquivo solicita a operação e o retorno do banco informa o resultado. Homologue obrigatoriamente esses comandos no convênio antes de produção. [Multipag, eventos de remessa](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=14) · [Movimentos G060/G061](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=94) · [Identificação do lançamento, G043](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=88)

**Retorno de pagamentos em conta.** `parse_bradesco_account_return` lê os bytes de um arquivo Multipag 089 com lotes de fornecedores C/20 na versão 045. Aceita as formas 01, 03, 05, 10, 41, 43 e 45. O resultado conserva as referências da empresa e do banco, datas e valores previstos e efetivos, inscrição do favorecido em B e autenticação em Z. As 25 posições do protocolo e as três posições seguintes, que indicam conversão para Pix, são campos distintos. [Manual Multipag Bradesco v08](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf)

```python
from pathlib import Path
from pagfor import parse_bradesco_account_return

retorno = parse_bradesco_account_return(Path("bradesco.ret").read_bytes(), production=True)
for lote in retorno.batches:
    for pagamento in lote.payments:
        print(pagamento.payer_reference, pagamento.effective_amount, pagamento.is_settled)
```

Informe `production=True` quando o arquivo vier do canal de produção. A baixa exige inclusão liberada com ocorrência `00`, confirmação da conta de destino, referências identificadas, datas válidas, pagamento integral e total do lote compatível. No crédito interno, a confirmação de efetivação pode vir sem B. Para TED ordinária, o leitor confere também o favorecido em B e a titularidade nas formas 41 e 43. A forma 10 de OP é lida estruturalmente em A/B/C/5/Z, inclusive ocorrências `5I` e `5J`, mas sempre fica em conciliação (`is_settled=False`). Pix, DOC histórico, TED por ISPB, conversão em Pix e complementos C ou 5 ficam para conciliação manual. O C traz retenções e conta substituta. O 5 preserva lista e horário de débito, códigos de lançamento/extrato, uso da empresa, documento e, nos pagamentos em conta, nome do reclamante, processo e PIS/PASEP judicial. Duplicidade do Nosso Número no arquivo também requer conferência. Os testes usam arquivos sintéticos. A homologação do convênio está pendente. [Eventos de retorno](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=15) · [Trailers e autenticação](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=22)

**Retorno de boletos.** `parse_bradesco_boleto_return(conteudo, production=True)` lê lotes `C/20` versão `040` do arquivo `089`. Para as formas `30` e `31`, a baixa exige ocorrência `00`, referências identificadas, J52 com pagador e beneficiário compatíveis, comprovante Z, código de barras e valor em reais conferidos e lote conciliado. Na forma Pix `47`, se houver J52, `pix_j52` expõe pagador, beneficiário, chave ou URL em `pix_key` (132–210) e TXID em `pix_txid` (211–240); `raw_j52` continua disponível. A confirmação de efetivação J/Z sem J52 também é aceita. Pix, títulos com desconto ou acréscimo e retornos com J53 ou segmento 5 ficam para conferência: `is_settled` permanece `False` no Pix. A homologação bancária permanece pendente. [Eventos do retorno](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=15) · [J52 Pix](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=27) · [Autenticação Z](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=29)

**Captura DDA.** Use `parse_bradesco_dda_return(conteudo_em_bytes)` para ler o retorno Multipag `089` de captura de títulos no lote de informação `I/03/022`. Cada título em `resultado.batches[i].titles` expõe G, H quando presente e Y-03 quando presente, incluindo beneficiário, código de barras, evento, datas, valores, Nosso Número e dados do pagador. O leitor aceita `G`, `G/H`, `G/Y-03` e `G/H/Y-03`, confere sequências, trailers e totais e preserva os segmentos físicos. As sentinelas `11111111` (à vista) e `99999999` (contra-apresentação) permanecem nos campos `*_raw` e não viram datas fictícias.

Captura DDA é somente conferência: não cria pagamento, não recebe `production`, não marca `is_settled` e não interpreta o J53 do retorno financeiro como título capturado. Títulos ou eventos repetidos são preservados. O `Y-51` não é aceito porque o próprio leiaute o classifica como somente remessa. Antes de produção, homologue o convênio e obtenha uma amostra real anonimizada: a documentação pública não confirma se este retorno entrega todo o DDA interbancário do contrato. [Manual Multipag, captura de títulos](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=45)

**Alegação DDA.** `generate_bradesco_dda_claims(company, sequence, generated_at, claims)` gera um arquivo de alegações `C/29/010` com registros `BradescoDdaClaim`; `parse_bradesco_dda_claim_return(conteudo)` lê as respostas para conferência. A operação é uma extensão baseada no manual Bradesco, sem paridade ACBr comprovada. A aceitação e o retorno dependem de contratação e homologação. [Manual Multipag, alegações](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=52)

Para baixa, o horário de geração do arquivo precisa ser válido em `HHMMSS`, e o J52 precisa trazer `01` nas posições 16–17, o código C004 de entrada de título. A conversão usada pelo escritor Delphi do ACBr grava `00` para inclusão liberada. O leitor conserva esse código quando recebido no J52 e mantém o pagamento para conferência. [Multipag, C004](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=66) · [Multipag, G017](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=82) · [Escritor Delphi de J52](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L542-L564) · [Mapeamento de movimentos Delphi](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L900-L916)

O campo `ted_purpose` preserva as cinco posições de finalidade da TED (220–224 do A). A finalidade `00100` identifica depósito judicial e exige conciliação manual, inclusive quando há segmento 5. A finalidade `00012` identifica boleto pago em cartório e pode admitir baixa pelas regras ordinárias. Finalidades ausentes da tabela publicada pelo Bradesco, inclusive `00000`, ficam para conferência. A finalidade `00110` exige que o titular da conta de destino seja o pagador. [Tabela de finalidades TED do Bradesco](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/multipag-tabela-de-ocorrencias-com-pix.pdf#page=5) · [Multipag, campo 5011 do segmento 5](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=109)

| Modalidade | Dados do `AccountPayment` |
| --- | --- |
| Crédito interno | Destino Bradesco (`237`) e `clearing_house_code="000"`. Omita `transfer_method` e `transfer_code`. |
| Crédito em poupança | Forma `05`: destino Bradesco (`237`), `BankAccount.account_type="03"` e `clearing_house_code="000"`. Omita `transfer_method`, `transfer_code` e `ispb`. |
| TED para outra titularidade | Forma `03`: destino em outro banco, `transfer_method="TED"`, `clearing_house_code="018"`, conta corrente (`account_type=None` ou `"01"`) e `transfer_code` com cinco dígitos. |
| TED de mesma titularidade | Forma `43`: mesmos dados da TED, com `Beneficiary.tax_id` igual ao CPF/CNPJ da `Company`. A seleção é automática e gera A/B em lote exclusivo. A manutenção aceita 519/999/510/511; a combinação exige homologação do convênio. |
| DOC | Destino em outro banco, `transfer_method="DOC"`, `clearing_house_code="700"` e `transfer_code` com dois dígitos. |

Na forma `43`, informe banco externo, câmara `018`, finalidade TED e deixe `ispb=None`; o adaptador grava `CC` para conta corrente ou `PP` para poupança em A.225–226. Não misture as formas `03` e `43` nem use retenções C ou Segmento 5 na forma `43`; a manutenção exige homologação. A forma `43` só é aceita após homologação com o convênio Bradesco. O crédito em poupança usa lote interno exclusivo da forma `05`; a manutenção aceita exclusão, reagendamento, bloqueio e liberação. Para TED à poupança externa e as novas validações de COMPE e ISPB, consulte [o guia](docs/pagfor-bradesco-ted-poupanca.md). O Segmento 5 continua indisponível nessa forma. Homologue a manutenção com o convênio. [G029 e P013 Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=83)

Para um Pix por dados bancários (tipo 05), use `PixTransferPayment` com `pix_key=None`. Para Pix por telefone internacional, e-mail ou chave aleatória, informe a chave no mesmo modelo. Uma chave vazia (`pix_key=""`) continua inválida. Em ambos os casos, use um `Beneficiary` completo com nome, CPF/CNPJ e `BankAccount` com banco, agência, conta, dígitos e `account_type` (`01` corrente, `02` pagamento ou `03` poupança). Informe em `ispb` uma string com exatamente oito dígitos, inclusive `00000000`.

O Pix por dados bancários pode coexistir com Pix por chave no mesmo lote `C/20/45/045` do arquivo `089`, com câmara `009` no A. Cada pagamento gera um A com CPF/CNPJ em 178–191, ISPB em 192–199 e tipo de conta em 200–201. O B05 grava a iniciação em 15–17, a inscrição em 18–32, o TXID opcional em 33–67, a mensagem opcional em 68–127, o tipo de conta em 128–129 e o ISPB em 233–240. No Pix Bradesco por chave e por dados bancários, os campos opcionais `pix_txid` e `message` aceitam, quando preenchidos, até 35 e 60 caracteres ASCII imprimíveis, respectivamente.

Com `PixChave` vazia, o ACBr deixa B05.128–226 em branco. O Python grava deliberadamente o `account_type` em B05.128–129 conforme G101 do manual Multipag. Para a chave CPF/CNPJ (tipo 03), informe `pix_key` igual ao `Beneficiary.tax_id`: com conta e ISPB completos, o gerador reproduz o B03 do ACBr. O G100 confirma o tipo 03, mas o G101 não descreve expressamente B.128–226 nessa variante; homologue a remessa com o Bradesco antes de produção. Pix sem conta do destino continua pendente de confirmação do leiaute. [Cobertura e campos do Multipag](docs/pagfor-cobertura.md#transferência-pix-por-chave-no-bradesco)

Para boletos, use `BoletoPayment` em um lote do serviço `20`, versão `040`. O gerador grava J e J52 por pagamento. Para boletos em reais, a forma é `30` quando o código de barras começa por `237` e `31` para outros bancos. Informe os 44 dígitos do código de barras, o pagador e o beneficiário. O campo opcional `sacador_avalista` aceita um `IdentifiedParty`. Use `our_number=""` para deixar o campo bancário em branco.

Para um pagamento de boleto por QR Code, informe em `pix_key` a chave estática ou a URL da cobrança dinâmica (até 79 posições). Informe `pix_txid` na cobrança dinâmica (até 30 posições). O TXID é opcional no QR estático. O gerador usa a forma `47`, identifica o arquivo com `PIX` e grava os dados do QR nas posições 132–240 do J52. Envie essa modalidade em arquivo próprio. [Manual Multipag Bradesco, páginas 24–27 e campo G102](https://wspf.banco.bradesco/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=24)

A URL dinâmica deve identificar o domínio do PSP e o caminho da cobrança, como `pix.example.com/cob/123`. O adaptador aceita também o prefixo `https://`. A validação verifica a estrutura do endereço localmente.

Para contas de concessionárias e tributos liquidados somente pelo segmento O, use `ConcessionPayment`. Informe o código de barras de arrecadação de 44 dígitos iniciado por `8`, o nome da concessionária, o vencimento, a data do pagamento, o valor e a referência da empresa. O campo `our_number` é opcional. O gerador grava um O por conta em lote próprio, com serviço `22`, forma `11`, versão `012` e indicador de débito `01`. Cabem até 99.999 pagamentos por lote. A validação do código verifica comprimento, dígitos e prefixo.

**FGTS (O + W1).** Para as guias FGTS Bradesco, use um lote exclusivo de `FGTSPayment`: cada guia grava O seguido de W1 no mesmo lote `C/22/11/012`, com sequenciais físicos próprios; somente o O compõe o total financeiro. O código óptico deve ter 44 dígitos e começar por `85` (segmento `5`). O indicador `6` usa DAC geral módulo 10 e o `8` usa módulo 11. O valor em centavos no código deve ser igual ao valor da guia. O convênio no código deve ser `0181` para `0418`/`0604` e `0182` para `0327`/`0337`/`0345`. Informe `due_date`, data e valor de pagamento, referência, receita `418`/`0604`/`327`/`337`/`345`, contribuinte `CNPJ` (14 dígitos) ou `CEI` (12), identificador FGTS, lacre e DV. A receita é normalizada para quatro dígitos. `concessionaire_name` é opcional e usa `CAIXA ECONOMICA FEDERAL` por padrão. Sem segmento 5, o lote comporta até 49.999 guias; com 5 em todas, até 33.333. O retorno lê W1 e disponibiliza seus campos em `fgts_w1_complements`, mas não há manutenção nem baixa automática de FGTS/W1; o N9 do Itaú permanece inalterado. Homologue a receita e o convênio antes do uso em produção. [Manual Multipag, páginas 32–33 e nota 3 do campo G029](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=32)

**Cancelar arrecadação agendada.** Reenvie o `ConcessionPayment` original como `BradescoScheduleInstruction(conta, nosso_numero_do_retorno, "cancel")`. O Nosso Número retornado é obrigatório e único no lote; vai em O.14, enquanto código de barras, referência, datas, valor e trailers são preservados. Se a remessa original já trouxer O.14, ele deve coincidir com o identificador retornado. A manutenção aceita apenas O isolado: reagendamento, FGTS O+W1 e complementos B ou 5 são rejeitados. [Manual Multipag, segmento O e G043/G060/G061](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=32)

**Remessa de GPS e DARF.** Passe um lote exclusivo de `GpsPayment` ou `DarfPayment` a `BradescoPagForGenerator().generate()`. O arquivo `089` usa serviço `22`, versão de lote `012` e indicador de débito `01`. Cada GPS (forma `17`) ou DARF comum (forma `16`) ocupa um registro N. Informe receita de quatro dígitos, CPF ou CNPJ válido, `payer_reference` de até 20 caracteres ASCII e `our_number=""`. Na GPS, informe `contributor_type` e competência `MMAAAA` com mês de 01 a 12. Para identificadores alternativos em GPS e DARF, consulte o [guia](docs/pagfor-bradesco-contribuinte.md). A referência zerada do DARF fica para conferência no retorno. Homologue o convênio com o banco antes do uso em produção. [Manual Multipag, cabeçalho e detalhes N1–N3](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=32)

**DARF Simples (N3).** Use uma tupla exclusiva de `DarfSimplesPayment`. A inclusão gera um N3 por guia no arquivo `089`, lote `C/22/18/012`, com débito `01` e movimento `N000`. A receita é fixa em `6106` seguida de dois espaços; CPF/CNPJ precisa ser válido, `payer_reference` comporta até 20 caracteres ASCII, `our_number` deve ser vazio e `due_date` deve ser `None`. O período ocupa N3.135–142 em `DDMMAAAA` — não `MMAAAA` — e o lote aceita no máximo 99.999 guias homogêneas. A manutenção aceita exclusão com `BradescoScheduleInstruction` e reagendamento estrutural no perfil ACBr explícito, sujeito a confirmação e homologação; W e baixa automática de retorno N3 seguem fora do escopo. Homologue obrigatoriamente o convênio e o arquivo aceito pelo Bradesco antes de produção. O exemplo fictício é gerado com `python examples/generate_pagfor_bradesco.py --darf-simples darf_simples_bradesco.rem`.

**GARE-SP (N4).** Use um lote exclusivo de `GareSpPayment` para inclusão: ICMS usa `C/22/22/012`, DR usa `C/22/23/012` e ITCMD usa `C/22/24/012`, todos no arquivo `089` com débito `01`. Cada guia gera um N4 de 240 posições. Informe receita não nula de quatro dígitos, CPF/CNPJ com dígitos verificadores válidos, inscrição estadual de 12 dígitos, etiqueta e parcela de até 13 dígitos, referência `MMAAAA`, vencimento, data e valores em centavos. Receita, juros e multa ocupam 15/14/14 posições, respectivamente; juros vem antes da multa. `our_number` e `receipt_messages` devem ficar vazios. A manutenção aceita exclusão com `BradescoScheduleInstruction` e reagendamento estrutural no perfil ACBr explícito, sujeito a confirmação e homologação; W e baixa automática de retorno N4 seguem fora do escopo. Homologue obrigatoriamente o convênio e as formas GARE-SP com o Bradesco antes de produção. O exemplo fictício é gerado com `python examples/generate_pagfor_bradesco.py --gare-sp gare_sp_bradesco.rem`. [Manual Multipag, N4](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=38)

**IPVA, DPVAT e licenciamento (N5–N7, perfil FEBRABAN).** Envie uma tupla homogênea e exclusiva de `IpvaPayment`, `DpvatPayment` ou `LicensingPayment` e chame `BradescoPagForGenerator().generate(remessa, tax_profile="febraban_compatibility")`. O perfil emite, respectivamente, `089/C/22/25/012`, `089/C/22/27/012` e `089/C/22/26/012`, todos com indicador de débito `01` e um N de 240 posições por guia. IPVA aceita opção `1`–`8`; DPVAT fixa `5`; licenciamento fixa `5` e exige retirada de CRLV `1` ou `2`. Informe receita não nula, CPF/CNPJ válido, exercício, RENAVAM, UF, município, placa, novo RENAVAM, valor, data e `payer_reference`; deixe `our_number=""`. O perfil usa o complemento FEBRABAN de 120 posições para corrigir a largura física de 239 posições do escritor ACBr. O segmento B é opcional apenas na inclusão; o segmento 5 tributário exige perfil ACBr explícito. W, DDA e DARJ não fazem parte desta rota. Cancelamento e reagendamento estruturais exigem também `tax_reschedule_profile="acbr_compatibility"`; bloqueio e desbloqueio continuam fora do perfil. Confirme e homologue essas operações com o banco. [Uso e limites](docs/pagfor-bradesco-veicular-manutencao.md) `parse_bradesco_tax_return(conteudo, production=True)` lê N5–N7 e expõe os campos em `guide.vehicle`, mas os mantém em conferência (`is_settled=False`), mesmo com Z. Gere somente arquivos fictícios com `python examples/generate_pagfor_bradesco.py --ipva ipva_bradesco.rem`, `--dpvat dpvat_bradesco.rem` ou `--licenciamento licenciamento_bradesco.rem`; a aceitação de remessa e retorno depende da homologação do convênio. [Manual Multipag, formas 25–27](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=34) · [Padrão FEBRABAN N5–N7](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=41)

**Cancelar tributos N1–N4 agendados.** Reenvie a guia GPS, DARF normal, DARF Simples ou GARE-SP original em um lote exclusivo como `BradescoScheduleInstruction(guia, nosso_numero_do_retorno, "cancel")`. O Nosso Número retornado é obrigatório e único no lote; a instrução grava `999` no N, preserva Seu Número, contribuinte, data, valor e o complemento fiscal N1/N4, inclusive o total do trailer e a forma GARE-SP. A guia original continua com `our_number=""`; o identificador bancário vai na instrução. Para reagendamento estrutural N1–N4, use `action="reschedule"`, a nova data e `tax_reschedule_profile="acbr_compatibility"`; a operação ainda depende de confirmação e homologação. FGTS O/W1 e baixa automática continuam fora desse fluxo. [Detalhes](docs/pagfor-bradesco-reagendamento-tributos-acbr.md) [Manual Multipag, segmento N e G043/G060/G061](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=33)

Confirme com o banco as posições 223–224 do cabeçalho de lote na homologação do convênio. O adaptador segue o ACBr e grava espaços para boletos e `01` para Pix. A tabela de títulos do manual reserva as posições 223–230 para espaços, enquanto a orientação do banco para a ocorrência AB indica `01`. [Manual Multipag, p. 24](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=24) · [Tabela de ocorrências, p. 3](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/multipag-tabela-de-ocorrencias-com-pix.pdf#page=3)

```bash
python examples/generate_pagfor_bradesco.py --boleto boletos_bradesco.rem
python examples/generate_pagfor_bradesco.py --pix pix_bradesco.rem
python examples/generate_pagfor_bradesco.py --concessionaria agua_bradesco.rem
python examples/generate_pagfor_bradesco.py --fgts fgts_bradesco.rem
python examples/generate_pagfor_bradesco.py --darf-simples darf_simples_bradesco.rem
python examples/generate_pagfor_bradesco.py --ipva ipva_bradesco.rem
python examples/generate_pagfor_bradesco.py --dpvat dpvat_bradesco.rem
python examples/generate_pagfor_bradesco.py --licenciamento licenciamento_bradesco.rem
python examples/generate_pagfor_bradesco.py --retencoes retencoes_bradesco.rem
```

Use `test_mode=False`. O gerador rejeita `test_mode=True` com um diagnóstico no campo `test_mode`. Combine o procedimento de teste com o Bradesco para o convênio que será usado.

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `BradescoPagForGenerator().generate(remittance, darj_profile="acbr_compatibility")`. O perfil reproduz o writer ACBr em `089/C/22/21/040`, com indicador de débito em branco — deliberadamente diferente do `012/01` de N1--N4. `parse_bradesco_tax_return(conteudo, production=True)` lê o mesmo envelope para conferência e expõe `payment.darj` com receita, inscrição, IE, origem, valores, vencimento e período/parcela; B, W e Z permanecem disponíveis nos campos brutos. Mesmo com confirmação de produção, `is_settled` é sempre `False` para DARJ. Ele rejeita `dda=True`; não inclui manutenção nem baixa automática. É necessário homologar a remessa e o retorno do convênio antes de produção. Gere o arquivo fictício com `python examples/generate_pagfor_bradesco.py --darj-acbr darj_bradesco.rem`.

## PagFor Caixa

`payment_messages` informa mensagens individuais nos pagamentos em conta, inclusive em vários lotes. [Uso e limites](docs/pagfor-caixa-informacao-individual.md)

**Exclusões em vários lotes.** `generate_cancellation_batches(remessas, operations=("account", "tax"), original_agreement_code=..., last_file_sequence=...)` reúne exclusões das modalidades suportadas, validando cada lote, convênio, NSA e duplicidades. Use uma operação por lote: `account`, `order`, `boleto`, `concession`, `fgts`, `tax` ou `payroll`. As combinações e os resultados ainda precisam ser homologados com a Caixa.

`generate_tax_cancellation` também gera exclusão estrutural de DARF Simples e GARE-SP em lotes próprios, preservando os dados da guia. A aceitação dessas exclusões e a chave de identificação precisam ser homologadas com a Caixa.

**Retorno com vários lotes.** Use `parse_caixa_return(conteudo, production=True)` para ler conta, ordem de pagamento, folha, boletos, arrecadação e tributos na ordem do arquivo. `batch_types` identifica a modalidade de cada lote. Referências e protocolos duplicados são conferidos entre modalidades. Folha, ordem de pagamento e Pix QR permanecem para conferência; o arquivo Pix deve conter apenas lotes Pix. Homologue os retornos com a Caixa.

Para examinar o formato estrutural herdado do ACBr com W em tributos, informe `acbr_w_compatibility=True` em `parse_caixa_return` ou `parse_caixa_tax_return`. Cada W fica integralmente em `payment.raw_w_complements` e impede a baixa automática desse pagamento. A opção também aceita Z após W em guias estruturais; sem a opção, as restrições anteriores permanecem. A Caixa documenta W para arrecadação O, não para N: obtenha confirmação e homologue o retorno real antes de usar o formato.

**Arquivo com vários lotes.** Use `CaixaPagForGenerator(config).generate_batches((remessa_a, remessa_b))` para reunir lotes de inclusão compatíveis no mesmo arquivo. Empresa, convênio, sequência, data/hora e ambiente devem coincidir; os números de documento devem ser consecutivos ao longo do arquivo. Pix QR exige arquivo separado das demais modalidades. Os perfis opcionais `tax_profile` e `darj_profile` são aplicados aos lotes tributários correspondentes. No multilote, até o DARJ de compatibilidade precisa de referência numérica positiva e consecutiva, embora a API unitária aceite outros valores. O limite é de 9.998 lotes e 999.999 registros físicos, com rejeição integral em caso de erro. A inclusão de folha permanece na API específica de lote único. Homologue as combinações com a Caixa. [Manual Caixa, seções 3.2–3.3](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=6)

`CaixaPagForGenerator(config).generate(remittance)` gera um lote de pagamentos em conta (A/B), guia de depósito judicial (A/B), Ordem de Pagamento à disposição (A/B), boletos (J/J52), Pix QR dinâmico com vencimento (J/J52 Pix), arrecadação com código de barras (O), FGTS (O/W1), ou GPS, DARF e GARE-SP sem código de barras (N). O arquivo usa o leiaute `080` e o lote usa o leiaute `041`. Informe o parâmetro de transmissão de dois dígitos fornecido pela Caixa em `CaixaPagForConfig(transmission_parameter="07", environment="T")`. O exemplo usa um parâmetro fictício. Combine `T` com `test_mode=True` e `P` com `test_mode=False`.

Em `Company.agreement_code`, informe os 12 dígitos do convênio no formato `CCCCCCTTNNNN`, com seis dígitos de identificação, tipo de compromisso `01` (fornecedor) ou `03` (autopagamento) e quatro dígitos do compromisso. Use banco de origem `104`. Para contas Caixa com operação, componha `account_number` com quatro dígitos de operação e oito de conta. Para contas sem operação, informe o número da conta. Omita o DV combinado de agência/conta. Use `AccountPayment.reference` como número de agendamento positivo de até seis dígitos e incremente-o de um em um dentro do arquivo.

No compromisso `03`, a remessa aceita TED de mesma titularidade, boletos convencionais e contas de arrecadação. Inclusão, exclusão e combinação de lotes dependem de homologação; os retornos desse compromisso ficam para conferência, sem baixa automática. [Manual Caixa, autopagamento](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=5)

**Folha salarial Caixa.** `CaixaPagForGenerator(config).generate_payroll(remittance)` gera exclusivamente inclusão `104/080/C/30/01/041`, com A+B por empregado. Use compromisso `02` (salário) ou `06` (ampliação de base) no convênio, por exemplo `001234020098`; `generate()` atende compromisso `01` de fornecedores e `03` de autopagamento. Cada empregado é `CaixaPayrollPayment(AccountPayment(...), PostalAddress(...))`: o `PostalAddress` obrigatório alimenta B.09–B.16. O `AccountPayment` deve ter banco `104`, câmara `"000"`, `account_type` omitido ou `"01"`, sem TED, DOC, OP, Pix, ISPB, conta de pagamento ou complemento do BB. A conta precisa ser a conta-salário habilitada no convênio; o modelo não consegue verificar esse atributo contratual. As referências são numéricas, positivas, consecutivas e serializadas em seis posições dentro do lote, que suporta até 49.999 empregados. Para excluir empregados selecionados, use `generate_payroll_cancellation(remessa, original_agreement_code=..., last_file_sequence=...)`; homologue inclusão e cancelamento antes de produção. [Manual Caixa, folha e segmentos A/B](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=13)

**Retorno de folha Caixa.** `parse_caixa_payroll_return(conteudo_em_bytes, production=True)` lê somente `104/080/C/30/01/041` dos compromissos `02` e `06`. Cada empregado deve ter `A → B`, com `Z` opcional após B; a API devolve `CaixaAccountReturn` com referências, datas, valores, endereço e autenticação quando recebida. `parse_caixa_account_return()` continua exclusivo de fornecedores `C/20`. Mesmo em produção, todo `payment.is_settled` permanece `False`: o retorno serve à conferência e não faz baixa automática até existir amostra homologada do convênio. [Manual Caixa, folha e comprovante Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=13) · [Testes posicionais](tests/test_pagfor_caixa_payroll_return.py)

| Modalidade | Forma | Dados do pagamento |
| --- | --- | --- |
| Folha salarial Caixa | `01` | Chame `generate_payroll()` com `CaixaPayrollPayment`, `PostalAddress`, compromisso `02` ou `06`, banco `104`, câmara `000` e conta-salário. |
| Retorno de folha Caixa | `01` | Chame `parse_caixa_payroll_return()` para conferir A/B/Z de `C/30`, compromissos `02` ou `06`; nunca efetua baixa automática. |
| Crédito em conta corrente Caixa | `01` | Banco `104`, câmara `000`. Omita `transfer_method` e `transfer_code`. |
| Crédito em conta-poupança Caixa | `05` | Banco `104`, `BankAccount.account_type="03"`, câmara `000` e A.18=`2`. Omita `transfer_method`, `transfer_code` e `ispb`. |
| Retenções de fornecedor | `01`, `03`, `05` ou `41` | `CaixaRetentionPayment(AccountPayment(...), (Cnab240Retention(...),))` gera A/B/C por retenção. |
| Ordem de Pagamento à disposição | `10` | `CaixaOrderPayment` com `AccountPayment(transfer_method="OP")`, câmara `700`, B.23 e A.18 explícitos. |
| Guia de depósito judicial | `71` | `CaixaJudicialDepositPayment` exclusivo, A/B, identificador judicial Caixa de 18 dígitos. |
| TED para conta corrente | `41` | Outro banco, câmara `018`, `transfer_method="TED"`. Omita `transfer_code`. |
| DOC (leiaute histórico) | `03` | Outro banco, câmara `700`, `transfer_method="DOC"` e finalidade `01` a `11` em `transfer_code`. |
| Boleto próprio ou de outro banco | `30` ou `31` | `BoletoPayment` com o código de barras de 44 dígitos. O banco emissor determina a forma do lote. |
| Pix QR dinâmico com vencimento | `47` | `BoletoPayment` com a URL CobV sem protocolo em `pix_key`, em arquivo e lote exclusivos. |
| Arrecadação de concessionárias e órgãos públicos | `11` | `ConcessionPayment`, serviço `22`, um segmento O por conta. |
| FGTS Caixa 0181 | `11` | `FGTSPayment` exclusivo, com O seguido de W1 por guia. |
| DARF comum | `16` | `DarfPayment`, serviço `22`, N2 por guia e B opcional de impressão. |
| GPS | `17` | `GpsPayment`, serviço `22`, N1 por guia e B opcional de impressão. |
| DARF Simples | `18` | `DarfSimplesPayment`, serviço `22`, N3 com receita fixa `6106` e sem vencimento. |
| DARJ do Rio de Janeiro (perfil ACBr) | `21` | `DarjPayment` exclusivo com `darj_profile="acbr_compatibility"`. |
| GARE-SP ICMS, DR ou ITCMD | `22`, `23` ou `24` | `GareSpPayment` exclusivo, um N4 por guia. |

O crédito em conta-poupança usa lote interno exclusivo da forma `05`. Não misture as formas `01` e `05`; TED, DOC e OP não usam esta modalidade. Para solicitar exclusão, use `generate_account_cancellation` com os dados originais e o NSA seguinte. O cancelamento de poupança segue a estrutura geral do manual e precisa de homologação específica com a Caixa. [G029](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=41) · [A.18](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=17)

**Dados adicionais de fornecedor (segmento B).** `AcbrSupplierSegmentBPayment(payment, (segmento_b, ...))` permite informar um ou mais B com endereço, vencimento e valores auxiliares, substituindo o B neutro. O CPF/CNPJ deve coincidir com o favorecido. A opção pode ser combinada com `CaixaRetentionPayment` para gerar `A → B* → C*`; ISPB, aviso ao favorecido, unidade gestora e exclusão não são aceitos. No retorno, `raw_b_complements` preserva os registros completos; dados adicionais ou B repetidos exigem conferência, sem baixa automática. Isso também passa a valer para retornos com endereço que antes podiam ser baixados automaticamente. O formato segue o escritor Caixa do ACBr e requer homologação do convênio. [Escritor Caixa](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas#L252-L306) · [Testes](tests/test_pagfor_caixa_supplier_b.py)

**Retenções de fornecedor (segmento C).** Envolva o pagamento em `CaixaRetentionPayment(payment, retentions)`, com uma tupla não vazia de `Cnab240Retention`. Cada retenção gera um C depois do A/B, sem alterar o total financeiro; C ocupa um detalhe físico e o lote suporta no máximo 99.999 detalhes. A rota aceita somente conta corrente ou poupança nas formas `01`, `03`, `05` e `41`; não aceita conta de pagamento, OP, Pix, boletos, tributos ou cancelamento. `parse_caixa_account_return()` lê `A → B* → C*`, com `Z` opcional, devolve os valores em `payment.retentions` e preserva cada linha em `raw_c_complements`; qualquer C mantém `is_settled=False` para conferência. Homologue uma remessa e um retorno reais, especialmente com mais de um C. [Escritor Caixa ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_caixa.py)

**Pagamento parcelado.** Envolva o pagamento em `CaixaInstallmentPayment(payment, installments=3, block_remaining=True, frequency="1", day_or_period=5)`. A frequência `1` usa dia fixo do mês, `2` um intervalo em dias e `3` o dia útil do mês; `installment_number` pode ser informado e é `0` por padrão. A data do pagamento é a da primeira parcela. Além de pagamentos em conta, o wrapper aceita OP e guia judicial; essas combinações exigem homologação específica. A biblioteca grava os indicadores, sem calcular datas futuras ou multiplicar o total do lote. No retorno, os indicadores são preservados e pagamentos parcelados ficam para conferência; a exclusão parcelada depende de confirmação da Caixa. Homologue antes de produção. [Manual Caixa, A.25–A.29](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=18) · [Testes](tests/test_pagfor_caixa_installments.py)

**Ordem de Pagamento à disposição.** Use um lote exclusivo de `CaixaOrderPayment(payment, beneficiary_document, destination_account_type)`. O `payment` interno é um `AccountPayment` com `transfer_method="OP"`, câmara `"700"`, `transfer_code=None` e `ispb=None`; sua referência continua sendo o agendamento numérico, positivo, consecutivo e de até seis posições. `beneficiary_document` é o número/código do favorecido e ocupa B.23 (211--225), com até 15 caracteres ASCII imprimíveis. Informe explicitamente `destination_account_type` como `"0"`, `"1"` ou `"2"` para A.18: o manual lista esses valores, mas não fixa qual usar para OP. Banco, agência, conta e DVs continuam sendo os dados de `Beneficiary.bank_account` e são serializados como informados, sem defaults criados pelo adaptador. A saída é `104/080/C/20/10/041`, com A+B por OP. A exclusão está disponível por generate_order_cancellation, mas não há baixa automática; homologue inclusão, exclusão e retorno com o convênio antes de produção. Execute `python examples/generate_pagfor_caixa.py --ordem-pagamento op.rem` para um arquivo de teste estrutural. [Manual Caixa, A](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=17) · [B.23](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=20)

**Guia de Depósito Judicial (forma 71).** Use um lote exclusivo de `CaixaJudicialDepositPayment(beneficiary, address, payment_date, amount, reference, judicial_identifier)`. O favorecido é um `IdentifiedParty` com CPF/CNPJ, e o `PostalAddress` é obrigatório no B. A remessa é `104/080/C/20/71/041`: A.18 é `0`, câmara/banco/agência/conta de destino ficam zerados, e o identificador judicial numérico de 18 posições ocupa A.198--215. O identificador deve começar por `03`, `04`, `05`, `07` ou `12`; a referência é numérica, positiva, consecutiva e tem até seis posições. Não misture com outras formas. Para cancelar um agendamento, use `generate_judicial_deposit_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)` com os dados da inclusão aceita, inclusive referência, data, valor e identificador. Em multilote, use a operação `judicial_deposit`. A biblioteca não compara esses dados com a inclusão aceita. O manual descreve exclusão em A e guia judicial em A/B, mas não exemplifica sua combinação; homologue antes de usar. Verifique o retorno `BF` para confirmar a exclusão. O retorno da forma 71 é lido somente para conferência e nunca efetua baixa automática. Gere um arquivo estrutural fictício com `python examples/generate_pagfor_caixa.py --deposito-judicial deposito_judicial.rem`; homologue identificador, endereço e retorno reais com a Caixa antes de produção. [MO37270, forma 71 e segmento A](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=41) · [Segmento B](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=20)

Para arrecadação, informe os 44 dígitos do código de barras, começando por `8` e sem os quatro dígitos verificadores de bloco da linha digitável. A validação do código é estrutural. Use em `payer_reference` um número positivo de até 20 dígitos, incrementado de um em um dentro do lote. Omita `our_number` para deixar O.14 em branco. Execute `python examples/generate_pagfor_caixa.py --concessionaria agua.rem` para gerar um exemplo no ambiente de teste. No perfil padrão, O.15 fica em branco como no ACBr; para fundos vinculados, use a extensão documentada abaixo. [Manual Caixa, campos O.08–O.16](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=27)

**FGTS Caixa 0181 (O + W1).** Use um lote exclusivo de `FGTSPayment` para receitas `0418` ou `0604` (também aceitas sem o zero inicial). O código de barras precisa ter 44 dígitos, segmento `5`, arrecadador `0181`, indicador monetário `6` ou `8`, DAC geral válido e valor compatível com `payment_amount`; `0182`, `0327`, `0337` e `0345` são rejeitados. Informe `payer_reference` numérico, positivo, consecutivo e de até 20 posições, deixe `our_number=""`, e informe vencimento, data e valor. O W1 é local à Caixa: mantém seis espaços em 179–184, usa tipo de contribuinte `1 ` para CNPJ validado ou `4 ` para CEI de 12 dígitos, e aceita somente o par vazio de tipo/inscrição. O identificador FGTS tem 16 dígitos com os dois DVs módulo 11; lacre e DV do lacre são opcionais. Cada guia produz O/W1, ambos contam nos trailers, mas somente O entra no total financeiro; há no máximo 49.999 guias. No retorno, W19/01 é estruturado em `fgts_w1_complements`, sem remover `raw_w_complements`; não há baixa automática. A exclusão estrutural usa generate_fgts_cancellation e exige homologação da composição O/W1 e da chave de localização. Execute `python examples/generate_pagfor_caixa.py --fgts fgts.rem` para uma remessa de teste. Homologue convênio, contribuinte e retorno real antes de produção. [Manual Caixa, segmento W](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=29)

**Remessa de GPS, DARF e DARF Simples.** Use um lote exclusivo de `GpsPayment`, `DarfPayment` ou `DarfSimplesPayment`. Informe `payer_reference` como número positivo e consecutivo de até 20 dígitos e deixe `our_number=""`. Use CPF ou CNPJ válido e valores em `Decimal`. A GPS usa competência `MMAAAA` com mês de 01 a 12. O DARF Simples gera N3 em `104/080/C/22/18/041`, fixa a receita `6106` e exige `due_date=None`, pois N3 não possui vencimento. A remessa N3 é paridade estrutural com o ACBr: homologue o convênio antes de produção; a exclusão N3 está disponível estruturalmente e requer homologação; fundos vinculados não fazem parte deste perfil. [Manual Caixa MO37270, registros N](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=32)

**Complemento de impressão de GPS e DARF.** Para acrescentar endereço e telefone ao comprovante, envolva uma guia `GpsPayment` ou `DarfPayment` em `CaixaTaxPrintPayment(guia, PostalAddress(...), phone="...")`. Para DARF de fundos vinculados, a guia pode ser `CaixaLinkedFundsPayment(darf, beneficiary_tax_id)`, preservando o CPF/CNPJ do favorecido. O complemento é opcional: guias da mesma modalidade podem ser enviadas com ou sem ele. Cada B acompanha seu N, tem sequência física própria e conta nos trailers, sem alterar o valor financeiro; o limite do lote é 99.999 detalhes físicos. Número e CEP vazios no endereço são preenchidos com zeros; `phone` é opcional. O complemento é de inclusão e o manual informa que não consta no retorno. Homologue o arquivo com a Caixa antes de produção. Exemplo: `python examples/generate_pagfor_caixa.py --gps-impressao gps.rem`. [Manual Caixa MO37270, segmento B de tributos](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=35)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `CaixaPagForGenerator(config).generate(remessa, darj_profile="acbr_compatibility")`. O perfil reproduz o writer genérico do ACBr em `104/080/C/22/21/041`, com um N de 240 posições por guia e trailers Caixa normais. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e as referências de empresa/banco seguem o N8 compartilhado do ACBr. Ele não pertence ao fluxo padrão nem combina com `tax_profile` ou fundos vinculados. A exclusão estrutural tem API própria e depende de homologação; o retorno N8 é lido apenas para conferência. [Detalhes da exclusão](docs/pagfor-caixa-darj-exclusao-acbr.md) O MO37270 não documenta a forma 21; gere apenas arquivo de teste com `python examples/generate_pagfor_caixa.py --darj-acbr darj_caixa.rem` e homologue obrigatoriamente o convênio antes de produção. [Writer N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_caixa.py)

**GARE-SP (N4, perfil ACBr).** Envie um lote exclusivo de `GareSpPayment`: ICMS usa `080/C/22/22/041`, DR usa `080/C/22/23/041` e ITCMD usa `080/C/22/24/041`; modalidades distintas não compartilham lote. `payer_reference` segue a regra Caixa: número positivo, consecutivo e de até 20 dígitos. Diferentemente de GPS/DARF, o N4 genérico do ACBr preserva `our_number` opcional em N.38–57. Informe receita de quatro dígitos, CPF/CNPJ numérico, contribuinte, vencimento, inscrição estadual, etiqueta, referência `MMAAAA`, parcela, receita, multa, juros e data de pagamento. O total é a soma de receita, multa e juros; multa ocupa N4.202–215 e juros N4.216–229. `receipt_messages` é rejeitado, pois não há contrato Caixa comprovado para B/W/Z. `parse_caixa_tax_return` lê o N4 no perfil ACBr em `gare_sp`, preserva os campos comuns de N e `raw_guide`, mantém `guide=None` e `is_settled=False`, mesmo em produção; por padrão, B/W/Z são recusados. Com acbr_w_compatibility=True, W e Z são lidos para conferência. A exclusão N4 está disponível estruturalmente e requer homologação; baixa automática continua fora do escopo. Gere o exemplo fictício com `python examples/generate_pagfor_caixa.py --gare-sp gare_sp_caixa.rem` e homologue o arquivo aceito pelo convênio antes de produção. [Escritor Caixa](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas) · [N4 genérico](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas)

**IPVA, DPVAT e licenciamento (N5–N7, compatibilidade ACBr).** Este perfil é deliberadamente opt-in: chame `CaixaPagForGenerator(config).generate(remessa, tax_profile="acbr_compatibility")` com um lote homogêneo de `IpvaPayment`, `DpvatPayment` ou `LicensingPayment`. Ele emite, respectivamente, `104/080/C/22/25/041`, `104/080/C/22/27/041` e `104/080/C/22/26/041`, com um N de 240 posições por guia e sem B/W/Z. IPVA aceita a opção `1`–`8`; DPVAT fixa `5`; licenciamento fixa `5` e exige retirada de CRLV `1` ou `2`. Use `payer_reference` numérico, positivo e consecutivo, de até 20 posições, e deixe `our_number=""`. O MO37270 não lista as formas 25–27 para a Caixa e o escritor herdado do ACBr monta 239 posições, portanto esta saída corrige somente a largura estrutural para inspeção e futura homologação. `parse_caixa_tax_return` também lê N5–N7 apenas para conferência, expõe `CaixaTaxReturnVehicle` em `guide.vehicle`, por padrão recusa B/W/Z e mantém `is_settled=False`. A exclusão estrutural usa `generate_acbr_vehicle_tax_cancellation` e exige homologação; não há aceite bancário nem baixa automática. [Uso e limites](docs/pagfor-caixa-cancelamento-veicular-acbr.md) Gere apenas arquivos fictícios com `python examples/generate_pagfor_caixa.py --ipva ipva_caixa.rem`, `--dpvat dpvat_caixa.rem` ou `--licenciamento licenciamento_caixa.rem`. [MO37270, serviço 22 e formas documentadas](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=41) · [N5–N7 genérico do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L801-L864)

**GPS Caixa.** `GpsPayment.contributor_type` aceita CPF, CNPJ, NIT/PIS/PASEP, CEI, NB, título, DEBCAD e referência. Os identificadores diferentes de CPF/CNPJ ficam para conferência no retorno e exigem homologação. [Identificadores e limites](docs/pagfor-caixa-gps-contribuinte.md)

**DARF Caixa com outros identificadores.** Use `CaixaDarfContributorPayment` para NIT/PIS/PASEP, CEI, NB, título, DEBCAD ou referência; o campo `taxpayer_tax_id` da DARF deve ficar vazio. O retorno fica para conferência. [Uso e limites](docs/pagfor-caixa-darf-contribuinte.md)

**Fundos vinculados (extensão Caixa).** Para débito em conta FUNDEB, FNDE ou fundo municipal/estadual de saúde, envolva exclusivamente um `ConcessionPayment` ou `DarfPayment` em `CaixaLinkedFundsPayment(payment, beneficiary_tax_id)`. O adaptador grava o CPF/CNPJ do favorecido em O/N2.217–230; CNPJ ocupa as 14 posições e CPF é completado com três zeros à esquerda. Não misture O e N2 no lote. GPS, conta A, boleto, Pix, FGTS e cancelamento não pertencem a este perfil. A extensão segue o MO37270, mas não é uma conversão ACBr e o preenchimento de CPF precisa ser homologado com o convênio Caixa antes da produção. [Manual Caixa MO37270, O.15](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=28) · [N2.13.11](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=34)

**Excluir agendamentos tributários.** Chame `generate_tax_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)` com as guias originais de GPS, DARF, DARF Simples ou GARE-SP selecionadas. Preserve exatamente o `payer_reference` (Seu Número), a data agendada e os valores da guia; deixe `our_number=""`. O convênio original completo deve coincidir com `Company.agreement_code`, e `remittance.sequence` deve ser o NSA imediatamente posterior ao último arquivo enviado. O gerador emite o segmento N correspondente à guia com movimento `900`, N.09 em branco e total financeiro zero no trailer. Para evitar cancelar uma guia ambígua, ele rejeita no mesmo pedido a repetição de Seu Número, data e valor. A aceitação de exclusões de DARF Simples (N3) e GARE-SP (N4) depende de homologação. [Manual Caixa MO37270, seção 3.5 e registro N](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=32)

Para boletos, informe em `payer_reference` um número de agendamento de 1 a 999999 e incremente-o de um em um a cada boleto. Use `our_number=""` para deixar o número atribuído pelo banco em branco na remessa, conforme o campo J.24 do manual. O escritor ACBr também permite reproduzir um J.24 informado, com até nove caracteres. O J52 leva pagador, beneficiário e, quando informado, `sacador_avalista=IdentifiedParty(...)`. Para gerar um arquivo de teste, execute `python examples/generate_pagfor_caixa.py --boleto boletos_caixa.rem`.

**Pix QR dinâmico com vencimento (forma 47).** Use `BoletoPayment` em arquivo e lote exclusivos para cobranças CobV. Passe em `pix_key` a `location` do QR sem protocolo e com até 77 caracteres, por exemplo `pix.example.com/api/cobv/Ab9`. O trecho `cobv` deve aparecer imediatamente antes do token final. O gerador preserva maiúsculas e minúsculas da URL. Passe `pix_txid` somente se a integração fornecer um identificador de até 30 caracteres ASCII imprimíveis. Omita o marcador `***` do BR Code. Se recebido, ele deixa o campo TXID em branco. [Manual de Padrões do Pix, seção 2.5.2](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf#page=10)

Informe `due_date` e `payment_date`, os valores positivos de `title_amount` e `payment_amount` em `Decimal` e os ajustes aplicáveis em `discount` e `addition`. Use `payer_reference` numérico de 1 a 999999, em sequência consecutiva no lote, e deixe `our_number=""`. O `barcode` aceita `""`, 44 espaços ou 44 zeros. O convenente em `Company` deve ser pessoa jurídica e o `payer` deve ter o mesmo CNPJ e nome após normalização. Informe o beneficiário e omita `sacador_avalista`, que é rejeitado nesta forma.

O arquivo `080` leva o marcador `PIX` nas posições 172–174 e o lote usa `C/20/47/041`. Cada cobrança gera um J com 44 zeros no código de barras e um J52 Pix com a URL nas posições 132–210 (campo de 79 posições) e o TXID nas posições 211–240. O escritor Caixa do ACBr reconhece a forma 47, mas omite o marcador `PIX` e a URL/TXID no J52 Pix e deixa de aplicar os 44 zeros. A cobertura inclui inclusão, exclusão e leitura de retorno para conferência. O manual não apresenta exemplo de exclusão Pix com J52; o formato gerado é uma interpretação estrutural e precisa de homologação do convênio antes de produção. [Manual Caixa MO37270, J52 Pix (URL e TXID, p. 25)](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=25)

Cada lote admite uma única modalidade e pagamentos em parcela única. O campo A.23 (número do banco) fica em branco na remessa, conforme o manual da Caixa. Em caso de erro, consulte `result.errors`. Homologue o arquivo com a Caixa para o convênio antes do uso em produção. [Manual Caixa MO37270](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf)

**Excluir agendamentos em conta.** Chame `CaixaPagForGenerator(config).generate_account_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)` para crédito em conta (`01`), TED (`41`) ou DOC histórico (`03`). Use em `remittance.payments` os `AccountPayment` selecionados do agendamento, com o número original de documento, a data agendada e o valor. Informe o convênio completo de 12 dígitos da inclusão, incluindo o compromisso, e use em `remittance.sequence` o NSA imediatamente posterior ao último enviado à Caixa. [Manual Caixa MO37270, §§ 3.5–3.5.1](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=9)

O gerador preserva os números originais mesmo quando há lacunas na seleção e rejeita repetição do mesmo documento na mesma data. A leva movimento `900`, B acompanha o detalhe e o trailer conta as linhas físicas com total financeiro zero. A Caixa confirma a exclusão no retorno com a ocorrência `BF`. [Manual Caixa MO37270, campos A.06/A.07 e trailer 5](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=16) · [Tabela de ocorrências](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=43)

**Retorno de tributos sem código de barras.** Use `parse_caixa_tax_return(conteudo, production=True)` para lotes `C/22`, compromisso `01`, arquivo `080` e lote `041`. Cada pagamento expõe Seu Número, Nosso Número, contribuinte, ocorrências e o complemento bruto em `raw_guide`. Para DARF normal `16` e GPS `17`, os dados ficam em `guide`; a baixa exige hora válida no cabeçalho, inclusão com ocorrência `00`, receita de quatro dígitos, CPF/CNPJ numérico válido, valores conciliados e protocolo Z. Para DARF Simples `18`, `guide` expõe período, receita bruta, percentual, principal, multa e juros; aceita N e Z opcional, mas fica sempre para conferência (`is_settled=False`). Para DARJ `21`, `darj` expõe os campos N8; por padrão aceita somente N e permanece para conferência. GARE-SP `22`/`23`/`24` e tributos veiculares `25`/`27`/`26` também permanecem para conferência e, por padrão, recusam B/W/Z. No GARE-SP, os campos N4 estão em `gare_sp` e `guide=None`; nos veiculares, os dados ficam em `guide.vehicle`. As leituras de GARE-SP, DARF Simples e DARJ seguem os perfis ACBr e não comprovam aceite da Caixa. Agendamentos, exclusões, pagamentos sem Z e repetições de referência, guia fiscal ou protocolo ficam para conferência. A homologação com retorno real permanece pendente. [Registro N e complementos](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=32) · [Protocolo Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=40)

**Excluir agendamentos de boletos.** Use `generate_boleto_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)` com os `BoletoPayment` originais selecionados. Separe títulos Caixa (forma 30) e de outros bancos (31). Preserve `payer_reference`, data e valor agendados. Passe `our_number=""`, como pede J.24. A remessa leva o novo NSA, um J com movimento `999` por boleto, o respectivo J52 e total financeiro zero. [Manual Caixa, campos J.06, J.07 e J.22–J.25](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=20) · [Tabela G061](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=42)

Para excluir um Pix QR dinâmico com vencimento, use a mesma API com os `BoletoPayment` originais em arquivo exclusivo de forma `47`. Preserve o convênio, `payer_reference`, data, valor e dados do QR, e informe o NSA posterior ao último arquivo enviado. O J usa `999`, o J52 preserva URL/TXID e o total financeiro do lote é zero. A chave de cancelamento bancária inclui convênio/compromisso, número da empresa, data e valor. A biblioteca verifica referências e datas repetidas no pedido, mas não compara os dados com o arquivo de inclusão real: cabe ao usuário garantir a identidade e o valor originais. Confirme o resultado no retorno antes de considerar o agendamento excluído. O manual não exemplifica especificamente a exclusão de Pix com J52: a aceitação desse formato depende de homologação Caixa. [Regras de cancelamento](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=9) · [J e J52 Pix](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=25)

**Excluir agendamentos de arrecadação.** Use `generate_concession_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)` com os `ConcessionPayment` que deseja cancelar. Preserve o código de barras de 44 dígitos, a data, o valor e a grafia numérica original de `payer_reference` (até 20 posições, inclusive zeros iniciais). Deixe `our_number=""`. Cada conta gera um O com movimento `900` no lote 22/11, com seu valor original no detalhe e total financeiro zero no trailer. [Manual Caixa, campos O.06–O.14](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=27)

Para gerar uma exclusão Pix fictícia, execute `python examples/generate_pagfor_caixa.py --cancelar-pix-qr exclusao.rem`.

O processamento bancário de DOC foi encerrado em 2024. A opção DOC permite reproduzir o leiaute histórico. [Febraban](https://portal.febraban.org.br/noticia/4069/pt-br/)

## PagFor Itaú

Em remessas multilote para empresas do grupo, informe a empresa-mãe em `file_company` e a empresa debitada em cada lote. [Exemplo e limites](docs/pagfor-itau-grupo-empresarial.md)

**CPF na DARF.** O CPF da remessa de DARF e DARF Simples é alinhado à esquerda, seguido por três espaços, conforme o SISPAG. [Detalhes](docs/pagfor-itau-darf-cpf.md)

**Folha: histórico e complemento.** `ItauPayrollPayment` e `ItauSalaryCardPayment` aceitam `history_code` de `HP01` a `HP14`. Na folha convencional, `ItauPayrollPayment` também aceita endereço e e-mail para o segmento B opcional. O B isolado não constitui um holerite completo; confirme a contratação e homologue o arquivo. [Manual SISPAG](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=20)

**Complemento B em conta.** `ItauAccountSegmentBPayment` envolve o pagamento em conta e informa endereço, e-mail e aviso no segmento B. As faturas e a sequência lógica do pagamento são preservadas; a aceitação depende do convênio. [Manual SISPAG, B](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=20)

**Demonstrativo de boleto.** `ItauBoletoSegmentBPayment` acrescenta endereço, e-mail e faturas opcionais ao boleto convencional. A integração deve conciliar os valores das faturas e homologar a operação. [Utilização e limitações](docs/pagfor-itau-boleto-complementos.md)

O cancelamento de Pix agendado nas formas `45` e `47` não é gerado por arquivo: conforme o manual, ele deve ser solicitado pelo Itaú na Internet. A biblioteca rejeita essas instruções de exclusão. [Manual SISPAG, nota 8](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=54)

**Retorno com vários lotes.** Use `parse_itau_return(conteudo, production=True)` para ler conta, Pix, folha, boletos, arrecadação e tributos na ordem do arquivo. `batch_types` identifica a modalidade de cada lote. Autenticações repetidas entre modalidades impedem a baixa dos itens envolvidos; se houver Pix, o arquivo inteiro fica para conferência. Transferência Pix `45` preserva os dados e segmentos recebidos, sem baixa automática. A captura DDA continua em `parse_itau_dda_return`. Homologue os retornos com o banco.

**Manter um pagamento agendado.** Informe a forma original e o Nosso Número atribuído pelo Itaú no retorno em `ItauScheduleInstruction`. `action="change_amount"` exige somente `new_payment_amount=Decimal(...)` para alteração de valor (517); `action="reschedule"`, somente `new_payment_date` para alteração da data (519); e `action="cancel"` para exclusão (999) rejeita ambos. Envie um lote de instruções da mesma forma, separado das inclusões; os detalhes contam nos trailers, mas os totais financeiros ficam zerados. Para folha, informe `payroll=True` e a forma original `01` ou `60`; o lote usa serviço `30`. O aceite de cada operação depende de homologação. O banco confirma o resultado no arquivo de retorno. [Manual SISPAG v086, notas 10 e 17](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=57)

```python
from dataclasses import replace
from decimal import Decimal
from pagfor import ItauPagForGenerator, ItauScheduleInstruction, parse_itau_account_return

retorno = parse_itau_account_return(arquivo_ret)
lote = retorno.batches[0]
agendamento = lote.payments[0]  # Selecione o pagamento que deseja alterar.
comando = ItauScheduleInstruction(
    lote.form, agendamento.our_number, action="change_amount", new_payment_amount=Decimal("125.50"),
)
resultado = ItauPagForGenerator().generate(replace(remessa, payments=(comando,)))
```
**Retorno em conta.** `parse_caixa_account_return(conteudo, production=True)` lê os bytes de um retorno Caixa `080` com lotes `C/20`, versão `041`, nas formas `01/03/05/41/71`. O resultado preserva o documento de seis posições (A.16), as datas e os valores previstos e efetivos, os dados de B e o protocolo de Z quando presente. Na forma judicial `71`, A.178--217 permanece em `information` e `is_settled` é sempre `False`. Informe `production=True` somente para arquivo recebido em produção. [Manual Caixa MO37270, registros A/B](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=16) · [Registro Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=40)

**Retorno de Ordem de Pagamento.** `parse_caixa_order_return(conteudo, production=True)` lê exclusivamente o retorno `104/080/C/20/10/041`: exige A+B, aceita Z após B, sequência física e câmara `700`, e confere a contagem e o total do lote. O resultado expõe as ocorrências A (`BD`, `00`, `03`, `02` e outras), a inscrição de B, B.23 em `beneficiary_document_code` (normalmente devolvido em branco) e a autenticação/protocolo Z quando recebido. Mesmo em produção, `is_settled` permanece `False`: a biblioteca não associa o retorno a uma inclusão homologada nem baixa uma OP automaticamente. [MO37270, forma 10](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=41) · [Segmento A](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=17) · [Segmento B](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=20)

A baixa nas formas `01/05/41` requer ambiente `P`, inclusão de parcela única com ocorrência `00`, identificação do favorecido em B, valor efetivo integral e lote conciliado. A forma judicial `71` nunca dá baixa automática. Se houver Z, a baixa também exige protocolo numérico de 25 posições. Um mesmo documento no mesmo convênio, compromisso e data fica para conferência. A crítica `BD`, a exclusão `BF`, os retornos de teste e o DOC histórico ficam para conciliação manual. O MO37270 especifica A/B/Z para esse perfil. O C genérico do ACBr não tem leiaute Caixa confirmado. A homologação bancária está pendente. [Fluxo de retorno Caixa](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=8) · [Tabela de ocorrências](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=43)

**Retorno de arrecadação.** `parse_caixa_concession_return(conteudo, production=True)` lê lotes `C/22/11` do compromisso `01`, arquivo `080` e lote `041`. O segmento O traz a referência da empresa, código de barras, vencimento, data e valor previstos. O Z subsequente ao grupo formado por O e zero ou mais complementos W traz o protocolo após a efetivação. Para W1 de FGTS (`W19`, tributo `01`), `fgts_w1_complements` expõe sequência, receita, tipo e inscrição do contribuinte, identificador FGTS, lacre, DV e ocorrências, sem remover o W bruto de `raw_w_complements`. A baixa exige produção, ocorrência `00`, protocolo válido, dígito do código de barras e valor em reais coerentes, lote conciliado e identidade sem duplicidade no arquivo. A presença de W, inclusive FGTS 0181, mantém `is_settled=False` para conferência. Guias sem Z, marcadas com `BD` ou `BF`, ou com informação de fundos públicos em O.15 ficam para conferência. A homologação bancária permanece pendente. [Segmento O e identificação](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=27) · [Protocolo em Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=40) · [Dígito geral FEBRABAN](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20-%20C%C3%B3digo%20de%20Barras%20-%20Vers%C3%Ao%208%20-%2011_05_2026.pdf#page=14)

O leitor mantém para conferência a arrecadação de uso exclusivo do banco (segmento 9 do código de barras) e o FGTS dos convênios de arrecadação `0181` e `0182` (segmento 5). Para O/W/Z, W19/01 é estruturado em `fgts_w1_complements` e todo W permanece em `raw_w_complements`, sem baixa automática; W de outra variante continua somente bruto. [Leiaute de código de barras FEBRABAN, seção 5](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20-%20C%C3%B3digo%20de%20Barras%20-%20Vers%C3%Ao%208%20-%2011_05_2026.pdf#page=7) · [CNAB 240 FEBRABAN, nota G029](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=176)

**Retorno de boletos.** `parse_caixa_boleto_return(conteudo, production=True)` lê J/J52/Z dos lotes `C/20` nas formas `30`, `31` e `47`, arquivo `080` e lote `041`. O J traz o agendamento de seis posições (J.22), o valor do título e o valor pago. Nas formas 30/31, o J52 convencional traz os dados do pagador, beneficiário e sacador ou avalista. Na forma 47, o J52 Pix é obrigatório após J e expõe a URL (`pix_location`) e o TXID (`pix_txid`) retornados; Z continua opcional. O retorno D0 traz `01010001` em J.19. O leitor preserva esse campo e deixa `payment_date` sem data nesse caso.

A baixa das formas 30/31 requer produção, ocorrência `00`, J52 convencional compatível com pagador e beneficiário, protocolo válido em Z, boleto em reais com valor e fator de vencimento conferidos e lote conciliado. Ocorrências de agendamento ou exclusão, ajustes de desconto ou acréscimo e registros sem J52 ou Z ficam para conferência. Na forma 47, `00` significa efetivado e `BD`, apenas acatamento; ambos são somente leitura para conferência e nunca marcam baixa automática até a homologação do retorno do convênio. Ela não promete EndToEndId nem conciliação automática. O perfil convencional cobre somente o compromisso `01`; DDA e J53 de agregador seguem fora deste leitor. [J e J52 convencional no MO37270](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=21) · [J52 Pix no manual oficial Caixa](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=25) · [Protocolo Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=40) · [Código de barras de boleto Caixa](https://www.caixa.gov.br/Downloads/cobranca-caixa/ESP_COD_BARRAS_SIGCB_COBRANCA_CAIXA.pdf#page=28)

**Captura DDA.** Use `parse_caixa_dda_return(conteudo_em_bytes)` para ler o retorno Caixa `104/080` de varredura de boletos no lote de informação `I/03/__/041`. Cada título em `resultado.batches[i].titles` expõe o G obrigatório, o H quando recebido e o Y-03 quando recebido: cedente, código de barras, evento, datas, valores, descontos, multas, mensagens e dados do pagador. O cabeçalho do lote devolve a inscrição com 15 posições, incluindo zero à esquerda; por isso convênio, compromisso, conta e nome usam offsets próprios e não os do retorno financeiro Caixa. As sentinelas `11111111` e `99999999` permanecem em `*_raw` e não viram datas fictícias. Valores em Real usam duas casas; moeda variável usa cinco.

Captura DDA é somente conferência: ela não cria pagamento, não recebe `production`, não marca `is_settled`, não baixa, não agenda e não deduplica títulos ou eventos repetidos. G, H e Y-03 são preservados em `raw_segments`; combinações fora de `G`, `G/H`, `G/Y-03` e `G/H/Y-03` são recusadas. Homologue o convênio com retorno real anonimizado antes de produção, sobretudo o alcance do DDA contratado e os totais do lote. [MO37270, varredura DDA](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=10) · [Header DDA deslocado](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=14) · [G, H e Y-03](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=46)


A manutenção cobre as formas A `01/03/05/06/41/43/45`, J `30/31/47`, O `13/19` e N `16/17/18/21/22/25/26/27/35`. A instrução leva um único registro de detalhe. No `517`, o novo valor ocupa A.120–134, J.153–167, O.122–136; em N, GPS `17`.86–99, DARF `16` e DARF Simples `18`.106–119, DARJ `21`.120–133, GARE-SP ICMS `22`.125–138, IPVA `25`, licenciamento `26` e DPVAT `27`.95–108, e FGTS `35`.152–165. O Nosso Número ocupa 135–149 em A e 216–230 em J, N e O. DARJ e licenciamento seguem a compatibilidade do escritor ACBr para `517`/`519`/`999`, mas o manual SISPAG atual não confirma essas duas formas. Homologue qualquer manutenção Itaú — especialmente as formas Pix `45` e `47` — no convênio antes de produção. [Leiautes, totais e tributos do SISPAG v086](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=63)

Além dessas formas, a manutenção também cobre GNRE `91` em segmento O e serviço `22`: `517`, `519` e `999` usam os mesmos offsets O, Nosso Número e trailers zerados. Homologue a forma GNRE com o convênio antes de produção.

`ItauPagForGenerator().generate(remittance)` gera um lote por arquivo, na versão `081` por padrão. Para a versão recente, informe `file_layout="080"`. Pagamentos a fornecedores usam o serviço `20` e tributos usam o serviço `22`. Transferências usam lote `040`. Boletos, QR Pix, contas de concessionárias e tributos usam lote `030`. J e J52 repetem o sequencial do pagamento, assim como A e B. Os trailers contam todas as linhas físicas.

**Arquivo multilote.** Use `ItauPagForGenerator().generate_batches((remessa_conta, remessa_concessionaria, ...))` para reunir até 9.998 lotes válidos no mesmo arquivo. Cada `PaymentRemittance` continua homogênea, conserva serviço, forma, detalhes e trailer; empresa, NSA (`sequence`), data/hora de geração e ambiente precisam coincidir. A biblioteca valida todos os lotes antes de gerar bytes, renumera-os de `0001` a `9998` e recalcula o trailer de arquivo. `generate_batches((remessa,))` preserva exatamente os bytes de `generate(remessa)`. O SISPAG exige arquivo separado para Pix: um multilote pode conter somente lotes Pix (`45`/`47`) ou somente os demais lotes. A combinação de modalidades permanece sujeita à homologação do convênio. [Manual SISPAG, estrutura de arquivo](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=7) · [Lotes e totais](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=53)

### Faturas e retenções no segmento C

Para anexar uma ou mais faturas a um crédito em conta Itaú, envolva o
`AccountPayment` em `ItauInvoicePayment`. Cada `ItauInvoice` gera um C após
o A/B do pagamento e repete o mesmo sequencial lógico. `reference`,
`due_date` e `nominal_amount` são obrigatórios; CSLL, PIS, IR, ISS, COFINS,
desconto, abatimento, outras deduções, juros, multa e outros acréscimos são
`Decimal("0")` por padrão.

```python
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pagfor import ItauInvoice, ItauInvoicePayment, ItauPagForGenerator

fatura = ItauInvoice(
    reference="FAT-42", due_date=date(2026, 12, 20), nominal_amount=Decimal("123.45"),
    csll=Decimal("1.23"), pis=Decimal("0.80"),
)
pagamento = ItauInvoicePayment(remessa.payments[0], (fatura,))
resultado = ItauPagForGenerator().generate(replace(remessa, payments=(pagamento,)))
```

O valor financeiro dos trailers continua sendo `AccountPayment.amount`: a
biblioteca não presume que a soma dos documentos ou das retenções deva ser
igual ao valor pago. O invólucro serve às formas de conta `01`, `03`, `06`, `07`, `41` e `43`,
pode coexistir com `AccountPayment` simples da mesma forma, e não serve para
poupança `05`, Pix, boletos, tributos ou outros bancos. A referência tem até 20 posições; os
valores são `Decimal` em centavos, com até 13 algarismos inteiros. O arquivo
aceita no máximo 999.995 detalhes físicos. Homologue o segmento C com o
convênio Itaú antes de produção. [Escritor Itaú ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas) · [Testes de remessa](tests/test_pagfor_itau.py)

A poupança `05` rejeita `ItauInvoicePayment`: o manual SISPAG não lista
Segmento C para essa modalidade. As formas de mesma titularidade `06`, `07` e `43`
podem usar A/B/C, seguindo o mesmo sequencial lógico. [Segmento C SISPAG v086](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=22)

| Modalidade | Forma | Dados de `AccountPayment` |
| --- | --- | --- |
| Crédito em conta corrente Itaú | `01` | Banco `341`. Omita `transfer_method` e `transfer_code`. |
| Crédito em conta-poupança Itaú | `05` | Banco `341`, `BankAccount.account_type="03"`. Omita `transfer_method` e `transfer_code`. |
| Crédito em conta corrente da própria empresa | `06` | Banco `341`, CPF/CNPJ do favorecido igual ao da empresa e conta corrente (`account_type=None` ou `"01"`). Omita `transfer_method` e `transfer_code`. |
| Ordem de Pagamento à disposição | `10` | Use `ItauOrderPayment` com favorecido identificado e agência Itaú de saque. |
| Cheque pagamento/administrativo | `02` | Use `ItauCheckPayment` com favorecido identificado e agência Itaú de retirada. |
| TED para outro banco | `41` | `transfer_method="TED"` e finalidade de cinco dígitos em `transfer_code`. |
| TED da própria empresa para outro banco | `43` | Banco externo, CPF/CNPJ do favorecido igual ao da empresa, `transfer_method="TED"`, conta corrente e finalidade TED de cinco dígitos. |
| TED para corretora por ISPB | `41` ou `43` | `transfer_method="TED"`, câmara `888`, `ispb` de oito dígitos e finalidade TED de cinco dígitos. |
| DOC histórico | `03` | Outro banco, CPF/CNPJ do favorecido diferente do da empresa, `transfer_method="DOC"` e finalidade de `01` a `13` ou `99` em `transfer_code`. |
| DOC da própria empresa | `07` | Banco externo, CPF/CNPJ do favorecido igual ao da empresa, `transfer_method="DOC"` e finalidade de `01` a `13` ou `99` em `transfer_code`. |

Use `clearing_house_code="000"` nas modalidades internas, TED e DOC convencionais; a TED para corretora é a exceção explícita com `888`. Gere uma modalidade por arquivo. O adaptador compara CPF/CNPJ já normalizados pelo CNAB para selecionar `06`, `07` e `43`; uma poupança interna usa sempre `05`. `account_type="02"` e `payment_account_number` não pertencem à TED por ISPB deste perfil e são rejeitados. Conta-investimento continua fora do escopo. Em contas Itaú, use espaço em `branch_digit` e informe o DAC em `account_digit`. Em contas externas com DAC de dois caracteres, o ACBr usa `branch_digit` para o primeiro e `account_digit` para o segundo quando ambos são diferentes de zero. Para o DAC simples, use espaço em `branch_digit`.

**TED para corretora por ISPB.** Monte um `AccountPayment` com `Beneficiary` em conta corrente estruturada, `transfer_method="TED"`, `clearing_house_code="888"`, finalidade de cinco dígitos e `ispb` numérico de oito posições, inclusive `00000000` quando esse for o ISPB válido do participante. O lote é `341/C/20/41|43/040`: a forma `43` é selecionada quando o CPF/CNPJ do favorecido coincide com o da empresa. O Python grava o ISPB em A.105–112 e zeros em A.113–119, como o escritor ACBr; o B convencional continua com B.233–240 em branco. Não use `account_type="02"` nem `payment_account_number`: o manual menciona TED para conta de pagamento, mas a nota de tipo `PG` é descrita para Pix e o escritor ACBr não a emite nesta rota; ela ficou deliberadamente fora desta conversão. O retorno de câmara `888` fica para conferência, sem baixa automática. Gere um arquivo fictício com `python examples/generate_pagfor_itau.py --ted-ispb corretora.rem` e homologue o convênio antes da produção. [Manual SISPAG v086.2, segmento A](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=15) · [Nota 35](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=69) · [Escritor Itaú do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)

**Ordem de Pagamento à disposição.** Use `ItauOrderPayment(IdentifiedParty(...), withdrawal_branch, payment_date, amount, reference)` em um lote exclusivo para gerar `341/C/20/10/040` com A e complementos opcionais. A agência de saque deve ter exatamente quatro dígitos e não pode ser `0000`; ela ocupa A.24–28 com zero inicial. A.18–20 é `000`, A.21–23 é `341`, A.30–41 fica zerado e A.43 recebe `0`. CPF/CNPJ do favorecido é obrigatório no A.204–217. B e C dependem de serviços contratados e podem ser informados pelas opções de demonstrativo descritas abaixo. A manutenção aceita `ItauScheduleInstruction(payment_form="10", ...)` para 517 (valor), 519 (data) e 999 (exclusão), sempre com o Nosso Número do retorno. O manual prevê antecedência de um dia útil: a classe não calcula calendário bancário. Exemplo: `python examples/generate_pagfor_itau.py --ordem-pagamento op.rem`. Homologue o perfil escolhido com o convênio antes de produção. [Manual SISPAG, A e formas](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=15) · [Notas de OP e manutenção](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=50) · [Testes posicionais](tests/test_pagfor_itau_order_payment.py)

**Liquidação eletrônica por nota fiscal.** `ItauElectronicInvoicePayment` gera um lote exclusivo `341/C/20/32/040` com segmento A. Informe beneficiário, data, valor, referência e `identification_type`: `1` identifica pelo CNPJ do cedente; `2` usa o número da nota de até oito dígitos e exige conta do beneficiário; `3` usa CNPJ de terceiro ou filial diferente do pagador. O número é informado em `identification` para os tipos `2` e `3`; no tipo `1`, o CNPJ vai no beneficiário e esse campo fica vazio. Para o tipo `1` sem conta, o gerador usa banco `000` e conta em branco, variante cuja aceitação precisa ser confirmada com o Itaú. `ItauAccountSegmentBPayment` acrescenta identificação e endereço em B, necessário para CNPJ iniciado por cinco zeros. Para alterar valor, data ou cancelar, use `ItauScheduleInstruction` com `payment_form="32"` e o Nosso Número do retorno. `parse_itau_account_return` e `parse_itau_return` expõem `electronic_invoice` para conferência sem baixa automática. Homologue o convênio e a aceitação de B na forma 32 antes de produção. Exemplo fictício: `python examples/generate_pagfor_itau.py --liquidacao-nota liquidacao_itau.rem`. [Uso do B](docs/pagfor-itau-liquidacao-eletronica-b.md) · [Manual SISPAG, segmento A](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=18) · [Identificação, notas 31 e 32](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=69)

**Cheque pagamento/administrativo.** `ItauCheckPayment(IdentifiedParty(...), pickup_branch, payment_date, amount, reference)` gera lote exclusivo `341/C/20/02/040`, segmento A, com agência Itaú de quatro dígitos e conta/DAC zerados. Os cheques ficam à disposição do representante legal do pagador na agência indicada. A manutenção 517/519/999 usa `ItauScheduleInstruction(payment_form="02", ...)`; o retorno permanece para conferência, sem baixa automática. O manual prevê quatro dias úteis de antecedência, que não são calculados pela biblioteca. Confirme prazos, contratação e aceite do perfil escolhido com o banco antes da produção. [Manual SISPAG v086, prazos e forma 02](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=6) · [Conta e agência para cheque](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=58) · [Testes](tests/test_pagfor_itau_check_payment.py)

Para complementar OP ou cheque com endereço, use `ItauAccountSegmentBPayment(pagamento, address)`. Para demonstrativo com faturas, envolva `ItauInvoicePayment(pagamento, faturas)` nesse mesmo wrapper: a remessa terá A/B/C, com identificação do favorecido no B. O chamador deve conferir a conciliação dos valores das faturas com o pagamento; a biblioteca não a calcula. O B preenche UF nas posições 126–127 como no perfil existente, embora o quadro do manual não as descreva. Confirme os campos, a contratação e homologue o arquivo. [Manual SISPAG, segmentos B e C](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=21)

O campo de convênio fica em branco e as posições de sequência do arquivo recebem zeros. O modelo aceita `agreement_code=""` e uma `sequence` de 1 a 999999 para controle local. Use `test_mode=False` e selecione o ambiente de teste no canal de transmissão Itaú. O cabeçalho mantém `081` por padrão; `file_layout="080"` seleciona a versão recente. Confirme a versão aceita pelo convênio. [Manual SISPAG Itaú, seções 3 a 5](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf)

**Retorno de pagamentos em conta.** `parse_itau_account_return` recebe os bytes do arquivo SISPAG e lê lotes de fornecedores C/20, versão 040, com crédito interno (01, 05 e 06), DOC histórico (03 e 07), TED (41 e 43), cheque (02) ou OP (10). A forma 11, OP para acerto, é aceita somente no retorno. O ambiente é escolhido no canal de transmissão. A leitura padrão serve para conferência. Informe `production=True` quando a integração tiver recebido o arquivo pelo canal de produção. [Manual SISPAG, implantação](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=63)

```python
from pathlib import Path
from pagfor import parse_itau_account_return

retorno = parse_itau_account_return(Path("producao/fornecedores.ret").read_bytes(), production=True)
for lote in retorno.batches:
    for pagamento in lote.payments:
        print(lote.company_tax_id, pagamento.payer_reference, pagamento.our_number, pagamento.occurrences)
        if pagamento.is_settled:
            print(pagamento.effective_date, pagamento.effective_amount)
```

O A preserva as datas e valores previstos e efetivos, os 20 caracteres do campo de conta e as referências da empresa e do banco. Os complementos B, C e Z repetem o número do A. Um B pode acompanhar várias faturas C. O Z traz a autenticação e ambas as referências. `BD` indica agendamento e `CE`, cancelamento. A baixa exige versão 080, ocorrência de efetivação `00`, inclusão, origem e destino identificados, valores positivos e coincidentes, datas válidas e total do lote compatível. Havendo Z, as referências devem coincidir com o A. OP 10/11 fica sempre em conferência (`is_settled=False`), inclusive para `EM` (emitida) e `EX` (não sacada). Faturas com retenções ou acréscimos, TED especial de câmara 888 e retornos na versão 081 também ficam para conciliação manual. A leitura rejeita estrutura inválida, sequências divergentes e lotes de modalidades não suportadas. Os testes usam arquivos sintéticos. A homologação no convênio está pendente. [Segmentos A e B](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=15) · [Segmento C](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=19) · [Segmento Z](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=23) · [Ocorrências](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=47)

Quando uma ou mais faturas C seguem diretamente o segmento A, o leitor preserva as faturas e a autenticação Z opcional. O pagamento fica com `is_settled=False` para conferência, pois o Itaú prevê o retorno de B quando há demonstrativo C. A conciliação também fica manual se houver conteúdo nos campos reservados de C (30–37 e 231–240) ou Z (99–103 e 119–240). [Manual SISPAG, observações do segmento B](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=17) · [Campos reservados de Z](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=23)

**Retorno de boletos e tributos.** Use o leitor correspondente ao tipo de lote do arquivo. O resultado expõe os lotes em `batches` e os pagamentos de cada lote em `payments`.

**Retorno de arrecadação O/Z.** Chame `parse_itau_concession_return(conteudo, production=True)` com os bytes recebidos pelo canal de produção. O leitor atende concessionárias (serviço 20 ou 98, forma 13), tributos municipais (22/19) e GNRE ou outros tributos com código de barras (22/91). Cada pagamento informa o código de arrecadação, a nota fiscal, o valor previsto em `payment_amount`, o valor pago em `effective_amount` e a autenticação Z quando presente. [Manual SISPAG, segmentos O e Z](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=34)

Se duas inclusões no mesmo lote tiverem o mesmo Nosso Número, ambas ficam para conciliação manual. Instruções de alteração de data (519) ou exclusão (999) podem referenciar o mesmo agendamento.

A baixa automática exige arquivo 080, inclusão com ocorrência 00, valor integral em reais e conciliação do código de arrecadação e dos totais de lote. Com 48 dígitos, a conferência automática contempla o identificador 6 e os quatro dígitos locais. A forma 91 fica para conferência da receita e da nota fiscal. A validação usa arquivos sintéticos e os exemplos do manual. A homologação bancária está pendente. [Totais e código de barras](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=54) · [Regra da nota fiscal](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=59)

```python
from pathlib import Path
from pagfor import parse_itau_boleto_return, parse_itau_tax_return

boletos = parse_itau_boleto_return(Path("boletos.ret").read_bytes(), production=True)
guias = parse_itau_tax_return(Path("tributos.ret").read_bytes(), production=True)
for lote in guias.batches:
    for guia in lote.payments:
        print(guia.payer_reference, guia.payment_amount, guia.occurrences, guia.is_settled)
```

Informe `production=True` somente para retornos recebidos pelo canal de produção. A baixa exige arquivo 080, inclusão `000`, ocorrência `00`, origem identificada, Nosso Número, data de pagamento até a geração, valor positivo e totais compatíveis. Arquivos 081 e a leitura padrão ficam para conferência. O leitor rejeita uma estrutura inválida antes de entregar pagamentos.

O leitor de boletos verifica o código de barras, o dígito geral, os valores e a identificação das partes em J52 nas formas 30 e 31. Expõe as faturas C, suas ocorrências e a autenticação Z quando presentes. O QR Pix da forma 47 preserva chave/URL e TXID para conciliação manual. Um boleto sem J52 também fica para conferência. [Segmentos J/J52 e complementos](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=25)

O leitor tributário interpreta GPS, DARF, DARF Simples, GARE-SP ICMS, IPVA, DPVAT e FGTS. Verifica os quatro acumuladores do trailer e preserva os dados originais em `raw_tax_data`. As formas históricas de DARJ e licenciamento, divergências de identidade e GARE com honorários ou adicionais ficam para conferência. No FGTS, a conferência automática do código de barras abrange valores em reais, com 44 dígitos, ou 48 dígitos com cálculo módulo 10. Os testes de ambos os leitores usam arquivos sintéticos. A homologação bancária permanece pendente. [Segmento N e trailer](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=37) · [Composição das guias](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=72)

**Captura DDA.** Use `parse_itau_dda_return(conteudo_em_bytes)` para ler o retorno DDA Itaú no arquivo `084`, lote de informação `I/03/022`. Cada título em `resultado.batches[i].titles` sempre expõe o par G/H: cedente, código de barras, movimento, datas, moeda, valores, descontos, multa, instruções e o código de juros de G.240. O leitor confere sequências físicas, os totais do lote e os preenchimentos reservados. As sentinelas `11111111` (à vista) e `99999999` (contra-apresentação) permanecem em `*_raw` e não são convertidas em datas fictícias.

Captura DDA é somente conferência: não cria pagamento, não recebe `production`, não marca `is_settled`, não baixa nem deduplica títulos. Ela não se confunde com J53 de uma remessa de boletos. O manual oficial disponível é de janeiro de 2012; valide com o Itaú a versão `084/022` contratada e obtenha um retorno real anonimizado antes de produção. [Layout DDA Itaú, G/H e trailers](https://download.itau.com.br/bankline/varredura_dda_itau.pdf#page=8)

Para boletos, informe `BoletoPayment` com código de barras de 44 dígitos em reais, pagador, beneficiário e, se aplicável, `sacador_avalista`. A forma é `30` para títulos Itaú e `31` para outros bancos. Para QR Pix (forma `47`), use o mesmo modelo com `barcode=""` e informe em `pix_key` a chave estática ou o domínio e caminho da cobrança dinâmica, sem o prefixo `https://`. O J recebe o código de barras zerado. O J52 reserva 77 posições para chave/URL e 32 para `pix_txid`, opcional.

Como chave estática, o perfil SISPAG aceita CPF de 11 dígitos, CNPJ de 14 dígitos, chave aleatória em formato UUID, e-mail com domínio completo ou celular com `+`, dois dígitos de país, dois de DDD e nove de número, como `+5511991234567`.

Para transferir por chave Pix (forma `45`), use um arquivo exclusivo com objetos `PixTransferPayment` em `PaymentRemittance.payments`. O Itaú recebe os segmentos A e B com o mesmo sequencial. Informe o nome e CPF/CNPJ em `IdentifiedParty`. Se quiser enviar também os dados de conta corrente para conferência no DICT, use `Beneficiary` com a conta. A chave CPF/CNPJ deve corresponder ao documento do favorecido, o e-mail admite até 77 caracteres e a mensagem opcional admite até 65 caracteres ASCII imprimíveis. A tabela pública de B mostra 33–62 em branco, enquanto a nota 38 trata o TXID como opcional. [Manual SISPAG, segmento B](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=18) · [Dados bancários opcionais, nota 11](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=51) · [SISPAG, nota 38](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=60)

**Pix por dados bancários (perfil ACBr B05).** Para esta rota, use `PixTransferPayment` com `pix_key=None` e um `Beneficiary` com nome, CPF/CNPJ e `BankAccount` COMPE. A conta corrente usa `account_type="01"`; a poupança, `"03"`, ambas com agência, conta e DVs. A conta de pagamento usa `account_type="02"`, `payment_account_number` com exatamente 20 dígitos e `branch_number` numérico para A.225–229; os campos de conta convencional e seus DVs devem ficar vazios ou neutros. [Detalhes](docs/pagfor-itau-pix-conta-pagamento.md) O gerador converte o escritor ACBr em A/B: serviço `20`, forma `45`, câmara `009`, identificação `01`, `03` ou `PG` em A.113–114 e `B05` no B. `pix_txid` opcional ocupa B.33–62 (até 30 posições) e `message` opcional ocupa B.63–127 (até 65). `payment_account_number` é rejeitado em conta corrente ou poupança, para não ser ignorado; `"PG"` não é um valor público de `account_type`. Esta não é uma confirmação do leiaute público: a tabela pública de B mostra B.33–62 em branco, enquanto a nota 38 trata o TXID como opcional; nenhuma delas documenta B05. O ACBr 2784a56 escreve B05/TXID, portanto use este perfil apenas com homologação e contrato aplicável ao convênio. São rejeitados favorecido sem `Beneficiary` ou conta, banco `000`, qualquer ISPB informado, `pix_key=""` e TXID/mensagem acima dos limites. [Escritor Itaú do ACBr 2784a56](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L269-L388) · [SISPAG, transferência Pix](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=50) · [SISPAG, tipo de conta](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=59)

Na transferência, e-mail e chave aleatória são gravados em minúsculas. Para conferir uma conta externa cujo DAC tem dois caracteres, informe ambos, inclusive o zero. Por exemplo, `branch_digit="7"` e `account_digit="0"` geram `70` nas posições 42–43 de A. Para um DAC simples, use espaço em `branch_digit`.

**Folha convencional (perfil ACBr).** Use `ItauPayrollPayment(AccountPayment(...))` em uma remessa exclusiva para gerar `341/C/30/01/040`. O empregado deve ser `Beneficiary` com conta-corrente Itaú (`341`), câmara `000`, agência, conta e DVs estruturados; `account_type` pode ser omitido ou ser `"01"`. TED, DOC, Pix, ISPB, poupança, conta de pagamento, segmento C e baixa automática não fazem parte desta remessa. Cada empregado gera A e pode receber B opcional; A.218--219 fica em branco no perfil básico. Para holerite, informe `ItauPayrollStatement` com rubricas e totais: gera B/D/E e F opcional. A conciliação dos valores cabe à integração e a aceitação precisa ser homologada. [Uso e limitações do holerite](docs/pagfor-itau-holerite.md). Mesmo quando CPF/CNPJ do empregado coincide com o da empresa, a forma permanece `01`. O trailer reproduz o ACBr (quatro campos de 14 posições), mas diverge do trailer de conta-corrente no manual SISPAG v086.2; o cabeçalho usa `081` por padrão e aceita `080` por opção. Homologue obrigatoriamente com o convênio antes de transmitir. Gere um arquivo fictício com `python examples/generate_pagfor_itau.py --folha folha_itau.rem`. [Manual SISPAG v086.2](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=49) · [Escritor ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)

**Folha por Cartão Salário.** Use `ItauSalaryCardPayment(AccountPayment(...))` em uma remessa exclusiva para gerar o lote `C/30/60/040`. O favorecido deve ser `Beneficiary` com `BankAccount` do Itaú (`341`), agência, conta e DVs estruturados. Embora A.24–43 tenha 20 posições físicas, o escritor atual do ACBr preenche agência, espaço, conta e DVs; portanto a API não aceita nem inventa um número bruto de cartão de 20 dígitos. Cada funcionário gera somente A, sem B/C/D/E/F. O trailer salarial traz o total em 14 posições e os três acumuladores seguintes zerados. Não há holerite completo ou baixa automática na remessa; o histórico variável é opcional. A aceitação exige contrato e homologação do convênio Itaú. Gere um arquivo fictício com `python examples/generate_pagfor_itau.py --cartao-salario folha_itau.rem`. [Manual SISPAG v086, tipo 30 e forma 60](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=51) · [Escritor ACBr](https://svn.code.sf.net/p/acbr/code/trunk2/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas)

Para incluir, alterar ou excluir o holerite de um pagamento existente, use `ItauPayrollStatementInstruction` com os dados originais e o Nosso Número. [Uso e homologação](docs/pagfor-itau-holerite.md)

**Retorno de folha Itaú.** `parse_itau_payroll_return(conteudo_em_bytes, production=True)` lê `341/080|081/C/30/01|60/040` apenas para conferência. O lote expõe o perfil de trailer `sispag_standard_18v2` (total de 18 posições) ou `acbr_salary_4x14` (quatro acumuladores de 14 posições); as duas formas preservam A, B, C e Z, e deixam D/E/F em `payment.raw_complements`. As identidades do arquivo e de cada lote são validadas separadamente: o lote pode informar empresa e conta de débito distintas, conforme a contratação para empresas do grupo. Sequenciais, contagens e total do lote são conferidos. `parse_itau_account_return()` continua exclusivo a C/20. Mesmo em produção, `payment.is_settled` fica `False`; confirme a vinculação da empresa ao grupo no ERP e homologue o retorno. [Manual SISPAG, nota 1](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=45) · [Testes posicionais](tests/test_pagfor_itau_payroll_return.py)

```python
from datetime import date
from decimal import Decimal
from pagfor import IdentifiedParty, PixTransferPayment

pagamento = PixTransferPayment(
    beneficiary=IdentifiedParty("Fornecedor Exemplo", "12345678000190"),
    payment_date=date(2026, 12, 18),
    amount=Decimal("150.09"),
    reference="NF-32",
    pix_key="financeiro@example.com",
    message="Pagamento NF-32",
)
```

Para contas de concessionárias (forma `13`), use `ConcessionPayment` com os 44 dígitos da leitura óptica ou os 48 da representação digitável. No segmento O, a leitura óptica recebe quatro espaços à direita. A validação dos códigos é estrutural. Para J e O, informe `our_number=""`, pois o Itaú atribui o nosso número no retorno. Execute `python examples/generate_pagfor_itau.py --boleto boleto.rem`, `--pix pix.rem`, `--concessionaria conta.rem` ou `--gnre gnre.rem` para gerar cada exemplo. [Manual SISPAG, segmentos J, J52 e O](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=25)

Para IPTU, ISS e outros tributos municipais, use `MunicipalTaxPayment` em arquivo exclusivo. Ele gera o lote `C/22/19/030` e o segmento O no arquivo `081` por padrão, com `080` opcional. Informe um código municipal iniciado por `81`, com 44 dígitos ópticos ou 48 da linha digitável, identificador `6` ou `8` para valor em reais e valor compatível com `payment_amount`; `taxpayer_name`, vencimento, pagamento e `payer_reference` são obrigatórios. Para excluir (`999`), reagendar (`519`) ou alterar valor (`517`), use `ItauScheduleInstruction` com `payment_form="19"` e o Nosso Número devolvido pelo banco; o `519` exige a nova data e o `517`, `new_payment_amount`. Homologue o convênio antes da produção. [Manual SISPAG, O e movimentos](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=34)

Para GNRE e outros tributos estaduais com código de barras, use `GnrePayment` em arquivo exclusivo. Ele gera `C/22/91/030` e um segmento O. Aceita código óptico de 44 dígitos ou linha digitável de 48, com indicador monetário `6` ou `8`, dígitos verificadores e valor compatível com `payment_amount`. Informe a UF em `state` e a receita em `revenue_code` com seis dígitos ou na grafia `10009.9`. Em GNRE-SP da receita `10009.9` (substituição tributária por operação), `invoice_number` é obrigatório e gravado em O.163–171; nas demais GNRE ele deve ficar vazio e a remessa grava zeros. O trailer O reserva 15 zeros à quantidade de moeda (42–56). A fonte ACBr legada usa 18 zeros nesse ponto, mas o gerador segue o manual SISPAG v086 atual. Para `517`, `519` e `999`, use `ItauScheduleInstruction(payment_form="91", ...)` e o Nosso Número devolvido pelo banco. A baixa do retorno 91 continua manual até haver amostra homologada. [Manual SISPAG v086, segmento O e trailer](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=40) · [Regra de nota fiscal](https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf#page=70)

### Guias tributárias no segmento N do Itaú

Informe uma guia por objeto em `PaymentRemittance.payments`. Cada lote contém um único tipo de guia e um registro N por pagamento. Use valores em `Decimal` e `our_number=""`. Para GPS, DARF e GARE, o trailer acumula principal, outras entidades, acréscimos e total arrecadado. Para veículos, acumula valor bruto, desconto, zero e valor pago. Para DARJ, o ACBr grava somente o valor pago no campo financeiro de 18 posições do trailer.

| Guia | Modelo | Forma | Campo específico |
| --- | --- | --- | --- |
| GPS | `GpsPayment` | `17` | Informe o código de pagamento do ACBr e o identificador correspondente (CNPJ, CEI ou NIT/PIS/PASEP). |
| DARF normal | `DarfPayment` | `16` | Informe a receita, o período de apuração, o vencimento e a referência da guia. |
| DARF Simples histórico | `DarfSimplesPayment` | `18` | Use a receita `6106` implícita no modelo e informe `due_date` com o vencimento da guia. |
| GARE-SP ICMS | `GareSpPayment` | `22` | Informe `tax_type="ICMS"` e a referência em `MMAAAA`. O campo opcional `receipt_messages` gera o segmento W do comprovante. |
| IPVA | `IpvaPayment` | `25` | Informe a UF (SP ou MG), a opção de pagamento, o vencimento e o município. Em `amount`, informe o valor líquido. O valor bruto é a soma de `amount` e `discount`. A opção `2` é exclusiva de SP e exige desconto zero. |
| DPVAT | `DpvatPayment` | `27` | Informe a UF (SP ou MG), o valor e a data de pagamento. Deixe o município vazio ou zerado. |
| Licenciamento | `LicensingPayment` | `26` | Informe o município e o vencimento. Use `payment_option` para a opção do convênio, quando aplicável, e deixe `withdrawal_option=""`. O ACBr deixa o tipo de tributo em branco no segmento N. |
| DARJ do Rio de Janeiro | `DarjPayment` | `21` | Informe a receita, a inscrição estadual, o documento de origem, o período ou a parcela e as datas de vencimento e pagamento. O total soma principal, atualização monetária, mora e multa. |
| FGTS GRF/GRRF/GRDE com código de barras | `FGTSPayment` | `35` | Informe a receita, a inscrição (`CNPJ` de 14 dígitos ou `CEI` de 12), o nome do contribuinte, o código de barras, o identificador do FGTS, o lacre e seu dígito, a data e o valor da guia. |

Para gerar um exemplo de FGTS, execute `python examples/generate_pagfor_itau.py --fgts fgts.rem`. O registro N9 recebe a leitura óptica de 44 dígitos com quatro espaços à direita ou a linha de arrecadação de 48 dígitos. A validação do código é estrutural. O trailer soma `payment_amount` nos campos de principal e de valor arrecadado. [Manual SISPAG Itaú, anexo C, item 6](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=75)

Para guias de veículos, informe `revenue_code=""`, a placa sem separadores e o exercício em quatro dígitos. Preencha um dos dois campos de RENAVAM conforme o cadastro do DETRAN e deixe o outro vazio ou zerado. Para gerar um exemplo com IPVA de R$ 100,00, desconto de R$ 10,00 e pagamento de R$ 90,00, execute `python examples/generate_pagfor_itau.py --ipva ipva.rem`. Para GPS, use `python examples/generate_pagfor_itau.py --gps gps.rem`. [Manual SISPAG, anexo C](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=74)

DARJ e licenciamento seguem as formas de lançamento históricas do ACBr. Confirme a disponibilidade das formas 21 e 26 para o seu convênio. O manual do Itaú descreve quatro totais de 14 posições no trailer tributário. Para DARJ, o gerador acompanha o ACBr e grava o valor pago em 18 posições. Confirme a aceitação desse trailer na homologação. [Manual histórico SISPAG, DARJ](https://download.itau.com.br/bankline/SISPAG-CNAB_201001_empresa.pdf#page=63) · [Manual SISPAG, trailer do lote tributário](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=42)

O retorno tributário Itaú preserva todos os complementos B em `raw_b_complements`; `raw_b_complement` continua contendo o primeiro. B repetidos impedem baixa automática. Para DARJ, o leitor identifica o trailer estrutural de 18 posições como `trailer_profile="acbr_darj_18"`, mantendo os demais totais como desconhecidos e o pagamento para conferência. O trailer bancário de quatro acumuladores continua identificado como `sispag`. Esses formatos ainda precisam de retorno real homologado. [Testes](tests/test_pagfor_itau_tax_interoperability.py)

Para licenciamento na forma `26`, o leitor expõe contribuinte, data e valores do perfil estrutural ACBr, mantendo a guia para conferência, sem baixa automática. [Testes](tests/test_pagfor_itau_tax_interoperability.py)

Para imprimir informações na GARE-SP ICMS do Itaú, passe, por exemplo, `receipt_messages=("Processo 123", "Parcela 2")`. A tupla comporta até quatro linhas de 40 posições. O gerador converte o texto para maiúsculas sem acentos. Use `""` para reservar uma linha entre mensagens. O valor padrão `()` gera somente N. Com mensagens, o W seguinte repete o sequencial de N e entra na contagem física dos trailers. [Manual SISPAG, segmento W](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=40)

Para acrescentar informações W a outras guias ou arrecadações Itaú no perfil ACBr, use `ItauInformativeWPayment`. O retorno com W fica para conferência e a aceitação exige homologação. [Uso e limitações](docs/pagfor-itau-informacoes-w.md)

**Segmento B tributário.** Para acrescentar identificação e endereço a uma guia N1–N9, envolva-a em `ItauTaxSegmentBPayment(guia, (ItauTaxSegmentB(tax_id, PostalAddress(...), email=""), ...))`. Cada B vem logo após o N e antes do W de GARE-SP, repete o sequencial lógico do N como no ACBr e entra somente na contagem física dos trailers; ele não altera os valores financeiros. O wrapper aceita mais de um B. Homologue o arquivo e a versão do leiaute com o convênio antes de produção. [Escritor Itaú do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L590-L896) · [Testes posicionais](tests/test_pagfor_itau_tributos.py)

## PagFor Santander

**TED para instituição financeira.** `SantanderFinancialInstitutionTedPayment` gera os segmentos A e B para TED com câmara `810`, inclusive quando agência e conta são omitidas. O retorno permanece para conferência. A operação depende de homologação. [Como usar e limites](docs/pagfor-santander-ted-instituicao-financeira.md)

**Caixa “Autenticação”.** A forma 20 aceita `SantanderCashPayment`, com dados do convênio informados explicitamente. A leitura do retorno fica para conferência; remessa e manutenção precisam de homologação. [Uso e limites](docs/pagfor-santander-autenticacao.md)

`SantanderTaxScheduleInstruction` oferece manutenção estrutural de DARF Simples e GARE-SP com `acbr_compatibility=True`. A disponibilidade e o aceite exigem homologação. [Uso e limites](docs/pagfor-santander-manutencao-tributos-historicos.md)

**Manutenção de folha.** `generate_payroll_maintenance` recebe `SantanderScheduleInstruction` para bloquear (`block`, movimento `510`), liberar (`unblock`, `511`) ou solicitar exclusão (`cancel`, `999`). Para manter o histórico no segmento B, reenvie o mapa original em `credit_history_codes`; se omitido, será usado `00000`. O Nosso Número retornado pelo banco é obrigatório e único. A instrução `99` de exclusão segue a enumeração ACBr; o manual consultado prevê exclusão, mas não confirma explicitamente essa instrução. Homologue a operação com o Santander. [Manual Santander, notas 11–12](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf#page=11)

**Ordem de crédito por teleprocessamento (OCT).** `SantanderOctPayment` representa os dados da ordem; passe um lote exclusivo ao gerador para produzir a forma `35` com segmento I. `parse_santander_oct_return` e o leitor financeiro misto preservam o retorno para conferência, sem baixa automática. A operação e o convênio de cobrança exigem homologação. [Manual Santander, OCT](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=19)

A manutenção estrutural de OCT permite bloqueio e desbloqueio com perfil explícito e precisa de homologação. [Uso e limites](docs/pagfor-santander-oct-manutencao.md).

Na folha, `generate_payroll(remessa, credit_history_codes={"referencia": "2007"})` informa o histórico de crédito por referência do empregado. O código numérico aceita até cinco dígitos; empregados não listados mantêm `00000`. Referências ausentes ou ambíguas são rejeitadas. A disponibilidade do histórico depende do convênio e da homologação. [Manual Santander, nota 17](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf#page=11)

**Pix por QR estático.** Envolva uma `PixTransferPayment` com chave em `SantanderStaticQrPixPayment(payment)` para gerar a forma `45`, com segmentos A/B. Para conta de pagamento (`account_type="02"`), informe o número de 20 dígitos em `payment_account_number`; o segmento C o preserva. O `pix_txid` é opcional e, quando informado nessa modalidade, deve conter até 25 dígitos. A transferência Pix comum continua sem aceitar TXID. Homologue a modalidade e o retorno com o Santander antes de produção. [Forma 45](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=40) · [TXID](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=48)

**Manutenção Pix.** O bloqueio e o desbloqueio estruturais exigem `pix_maintenance_profile="structural"` e homologação com o Santander. [Uso e diferenças em relação ao ACBr](docs/pagfor-santander-pix-manutencao.md).

Nas rotas Pix, o número de conta de pagamento só é aceito quando representado no segmento C; nesse caso, os campos de agência e conta convencionais devem ser omitidos. Dados que seriam descartados são rejeitados.

**GPS e DARF no leiaute 010.** Para gerar uma inclusão no leiaute do manual Santander, use `SantanderPagForGenerator().generate(remessa, federal_tax_profile="santander_010")` com um lote de GPS ou DARF. O perfil usa a versão de lote `010`, receita de até seis dígitos e os códigos de identificação do manual. Sem essa opção, permanece o leiaute `030` herdado do ACBr. Em `generate_batches`, a opção é aplicada aos lotes GPS/DARF, preservando os perfis das demais modalidades; o arquivo precisa incluir ao menos um lote dessas guias. Os retornos `010` ficam para conferência, sem baixa automática. Homologue o convênio antes de usar em produção. [Manual Santander](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=26)

**Complemento B em boleto ou guia.** `SantanderConventionalSegmentBPayment` também aceita boleto convencional, GPS e DARF, com um `SantanderConventionalSegmentB` em `segments_b`. O B acompanha o J/J52 ou N e conta nos registros, sem alterar o valor pago. Histórico de crédito e código de unidade governamental são exclusivos do uso em conta; Pix QR e manutenção tributária não aceitam esse complemento. A inclusão depende de homologação com o banco.

**Retorno financeiro multilote.** Use `parse_santander_return(conteudo_em_bytes, production=True)` quando o mesmo arquivo `060` reunir lotes de conta (`A`, formas `01/03/05/10/45` ou `C/23/03`), folha (`A+B`, `C/30/01|05`), boletos (`J`, formas `30/31/47`), tributos (`N`, formas `16/17/18/22/23/24/25/26/27`) e arrecadação (`O`, `C/22/11`). O resultado preserva a ordem física dos lotes e os objetos de cada leitor especializado. Código ou protocolo de comprovante repetido entre modalidades mantém os lançamentos envolvidos para conferência; os demais controles de duplicidade continuam por modalidade. A folha, a OP/Recibo `10` e a GARE-SP `22/23/24` permanecem para conferência. A captura DDA `I/03/020` não é financeira e deve continuar em `parse_santander_dda_return`. Homologue combinações reais do convênio antes de automatizar baixas.

**Retorno de tributos sem código de barras.** Use `parse_santander_tax_return(conteudo_em_bytes, production=True)` para arquivos de produção `060` com lotes `C/22` das formas `16` (DARF normal), `17` (GPS), `18` (N3/DARF Simples, somente conferência ACBr), `22/23/24` (GARE-SP, perfil ACBr histórico) e `25/26/27` (tributos veiculares). Cada item expõe as referências da empresa e do banco, o contribuinte, os dados da guia e o comprovante Z quando presente. A baixa exige lote de movimento `030`, DARF ou GPS com CPF ou CNPJ numérico válido, valores conciliados e comprovante Z. DARF Simples/N3, GARE-SP, tributos veiculares, consultas `C/14`, lotes `010` e grupos com B ou W ficam para conferência. A homologação com retorno real segue pendente. [Manual Santander, seção 3.5](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=26) · [Critérios de conciliação](docs/pagfor-cobertura.md#retorno-de-tributos-sem-código-de-barras-no-santander)

O N3/DARF Simples `C/22/18/030` é aceito somente como compatibilidade com o perfil ACBr: expõe período, receita bruta, percentual, principal, multa e juros, mas sempre permanece em conferência (`is_settled=False`). O manual público Santander não lista essa forma; use retorno real e aceite do convênio antes de qualquer automação.

**Retorno de arrecadação.** Use `parse_santander_concession_return(conteudo_em_bytes, production=True)` para arquivos `060` com lotes `C/22/11`. Em `resultado.batches[i].payments[j]`, consulte o código de barras, as referências da empresa e do banco, a data e o valor do pagamento, as ocorrências de O e o comprovante Z. Para W1 de FGTS (`W19`, tributo `01`), `fgts_w1_complements` expõe sequência, receita, tipo e inscrição do contribuinte, identificador FGTS, lacre, DV e ocorrências; todo W continua em `raw_w_complements`. Informe produção somente quando a origem estiver confirmada. [Manual Santander, seção 3.6](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=33)

A baixa automática cobre saneamento, energia/gás e telecom no lote de movimento `030`, com valor em reais, ocorrência `00` e aviso de débito preenchido no trailer do lote. A autenticação e o protocolo de cada Z devem ser únicos no arquivo. O lote `010`, os grupos sem Z e os tributos ficam para conferência. Para FGTS do convênio `0181`, o manual exige W/W1 junto de O nos recolhimentos recursal (`418`) e filantrópico (`604`). O leitor estrutura W19/01 em `fgts_w1_complements`, preserva todos os W em `raw_w_complements` e não baixa FGTS/W automaticamente. Os campos de identificação são preservados para que o ERP possa localizar cada lançamento. A homologação com arquivo real está pendente. [Nota G031 e critérios de conciliação](docs/pagfor-cobertura.md#retorno-de-arrecadação-no-santander)

**Retorno de boletos.** Use `parse_santander_boleto_return(conteudo_em_bytes)` para ler lotes de fornecedores `C/20` no arquivo `060`. Os boletos convencionais Santander e de outros bancos (formas `30` e `31`) exigem lote `030` e J/J52 convencional, com B e Z opcionais. Cada item em `resultado.batches[i].payments` expõe código de barras, vencimento, valor nominal, ajustes, data e valor do pagamento, Seu Número, Nosso Número e as partes do J52.

Para boletos convencionais, informe `production=True` quando a origem de produção estiver confirmada. Para marcar `is_settled`, o leitor exige ocorrência `00` isolada, movimento de inclusão, aviso de débito, Z com autenticação e protocolo, identificação e valores coerentes. O Z é opcional no convênio. Pagamentos sem Z ou com ajustes ficam disponíveis para conferência.

Na forma `47` (boleto com Pix QR), o mesmo leitor aceita lotes `030` e `031`. Cada pagamento exige J seguido de J52 Pix, com Z opcional. B e J53 são erros estruturais. O complemento `pix_j52` expõe as partes e a chave ou URL Pix. O TXID, quando preenchido, vem do J em `pix_txid`. A leitura é exclusiva para conferência manual. `is_settled` permanece `False` mesmo em produção com ocorrência `00`.

A homologação com arquivos de retorno reais segue pendente nas formas `30`, `31` e `47`. [Critérios e fontes do retorno Santander](docs/pagfor-cobertura.md#retorno-de-boletos-no-santander)

**Captura DDA.** Use `parse_santander_dda_return(conteudo_em_bytes)` para ler retornos de captura de títulos no lote de informação `I/03/020`. Cada título em `resultado.batches[i].titles` expõe o segmento G, o H quando presente e o Y53 quando presente, incluindo cedente, código de barras, evento, datas, valores e limites de pagamento. O leitor aceita `G`, `G/H`, `G/Y53` e `G/H/Y53`, pois o próprio manual diverge sobre a obrigatoriedade de H. As sentinelas de vencimento `11111111` e `99999999` permanecem nos campos `*_raw` e não são convertidas em datas fictícias.

Captura DDA é somente conferência: ela não cria pagamento, não recebe `production`, não marca `is_settled` e não se confunde com o J53 de vínculo DDA de uma remessa de boletos. Títulos ou eventos repetidos são preservados. Valores nominais em Real usam duas casas e os de moeda variável usam cinco, mantendo também o campo bruto. Homologue com arquivos reais anonimizados do convênio antes de usar em produção. [Manual Santander, seção 3.7](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=35)

**Bloquear ou desbloquear um pagamento agendado.** Passe o `AccountPayment` da remessa original e o Nosso Número recebido do Santander para `SantanderScheduleInstruction`. Use `action="block"` para bloquear um pagamento liberado (510) ou `action="unblock"` para liberar um pagamento bloqueado (511). Envie um lote exclusivo de instruções da mesma modalidade. O banco informa o resultado no retorno.

```python
from dataclasses import replace
from pagfor import SantanderPagForGenerator, SantanderScheduleInstruction

comando = SantanderScheduleInstruction(pagamento_original, nosso_numero_do_retorno, action="block")
resultado = SantanderPagForGenerator().generate(replace(nova_remessa, payments=(comando,)))
```

**Manutenção de boleto convencional.** `SantanderScheduleInstruction` também aceita o `BoletoPayment` original, sem Pix ou B adicional, para `block`, `unblock` ou `cancel`. A remessa preserva J/J52 e o total, gravando o Nosso Número retornado pelo banco em J.203–222. O writer Santander ACBr deixa essa posição em branco; a implementação segue a identificação indicada no manual. A instrução `99` para exclusão vem do ACBr e não consta na tabela G012 consultada; confirme J/J52, identificação e comandos com o convênio antes de produção. [Manual Santander](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=22) · [Testes](tests/test_pagfor_santander_boleto_schedule.py)

**Manutenção de arrecadação.** `SantanderScheduleInstruction` também aceita `ConcessionPayment` para bloqueio, desbloqueio e exclusão. A exclusão e a compatibilidade com a inclusão legada exigem homologação. [Uso e limitações](docs/pagfor-santander-manutencao-arrecadacao.md)

**Manutenção de GPS/DARF.** Use `SantanderTaxScheduleInstruction` com a guia GPS/N1 ou DARF/N2 original, o Nosso Número retornado pelo banco e `action="block"`, `action="unblock"` ou `action="cancel"`. O lote deve conter exclusivamente instruções tributárias da mesma modalidade. A guia preserva Seu Número, data, valor e os campos fiscais; o Nosso Número retornado é único no lote e é gravado nas posições 38–57 do N. O gerador emite `510`, `511` ou `999` nas posições 15–17, mantém o total financeiro original e rejeita número bancário vazio ou repetido. Se a guia original já informar Nosso Número, ele deve coincidir com o da instrução. DARF Simples/N3 admite manutenção estrutural com `acbr_compatibility=True`, sujeita a homologação; autorização não é suportada. [Detalhes](docs/pagfor-santander-manutencao-tributos-historicos.md) A instrução 99 de cancelamento segue o ACBr e não está explicitamente listada no manual Santander. A homologação do convênio é obrigatória: o manual lista versão `010` para a remessa tributária, enquanto o perfil ACBr adotado emite `030`. [Movimentos G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [Identificação G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45)

O gerador mantém os dados e valores originais dos segmentos para crédito interno em conta corrente (01) ou poupança (05) e TED ordinária (03). A TED pode usar a câmara 018 com COMPE ou a 888 com ISPB, em conta corrente, poupança externa ou conta de pagamento; nesta última, o segmento C também é preservado. Para TED, atende às finalidades ordinárias exemplificadas em G013 A: 00001–00003, 00005–00010 e 00101. Outras finalidades, DOC e Pix nas instruções não estão cobertos. A manutenção da poupança depende de homologação; a instrução 99 de exclusão segue o ACBr e precisa de confirmação bancária. [Detalhes](docs/pagfor-santander-poupanca-manutencao.md) A exclusão depende da confirmação do código nas posições 16–17 do A para o tipo 9. A autorização pela instrução 14 depende da confirmação do tipo na posição 15. A homologação do convênio está pendente. [Manual Santander, movimentos G011/G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [Identificação G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45) · [TED por ISPB](docs/pagfor-santander-ted-ispb.md)

`SantanderPagForGenerator().generate(remittance)` gera uma remessa de fornecedores com um lote por modalidade. O arquivo usa a versão `060` do ACBr. Informe banco de origem `033` e o convênio completo de 20 dígitos em `Company.agreement_code`, composto por `0033`, quatro dígitos da agência do convênio e doze dígitos do número do convênio. Cada `AccountPayment` convencional continua gerando A e B neutro no lote `031`. No segmento A, a posição do DV da agência do favorecido fica em branco. O DV da conta ocupa a posição 42.

`payment_messages` informa uma mensagem individual no segmento A; no multilote, passe uma tupla por lote. Campos já usados por OP ou TED judicial não são sobrescritos. [Uso e limites](docs/pagfor-santander-mensagem-individual.md)

Para solicitar exclusão de agendamento em conta corrente, TED ordinária ou OP, envie o pagamento original envolvido em `SantanderScheduleInstruction(original_payment, our_number, "cancel")` por `generate` ou `generate_batches`. O Nosso Número recebido do banco é obrigatório; o segmento A recebe `999`, os complementos são preservados e os valores originais continuam no total do lote. O movimento 9 é previsto no manual, mas a instrução 99 segue a enumeração ACBr e não está explicitamente listada na tabela G012; confirme e homologue a exclusão com o convênio. [Manual Santander, G011 e G012](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=43) · [Escritor Santander ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas)

**Folha salarial.** Use `SantanderPagForGenerator().generate_payroll(remessa)` para o lote exclusivo `033/060/C/30/01|05/031`. Cada empregado é um `AccountPayment` com `Beneficiary`, CPF numérico válido, banco `033`, câmara `"000"`, sem TED, DOC, Pix, ISPB, conta de pagamento ou complemento B convencional. Conta corrente (`account_type=None` ou `"01"`) gera forma `01`; poupança (`"03"`) gera forma `05`; não misture as formas. A rota gera A seguido de B para cada empregado, com data de pagamento em B.128–135, valor do documento igual ao crédito e histórico `00000` por padrão, ou o informado em `credit_history_codes`. Cada lote limita-se a 49.999 empregados. Use `generate_payroll_batches((remessa_corrente, remessa_poupanca))` para compor lotes de folha no mesmo arquivo e `generate_payroll_maintenance_batches` para bloqueios, liberações ou solicitações de exclusão. Os mapas opcionais de `credit_history_codes` são informados por lote; cabe à integração conferir referências repetidas entre lotes. A exclusão de folha usa a rota de manutenção e depende de homologação. `generate()` continua sendo a rota de fornecedores. Homologue a remessa e o histórico de crédito no seu convênio antes da produção. [Manual Santander Folha CNAB 240 v12.1](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf) · [Testes posicionais](tests/test_pagfor_santander.py)

**Retorno de folha.** `parse_santander_payroll_return(conteudo_em_bytes, production=True)` lê `033/060/C/30/01|05/031` para conferência. Cada empregado deve ter exatamente o par físico `A → B`; o resultado reutiliza `SantanderAccountReturn`, preservando referências, datas, valores, CPF e ocorrências. O cabeçalho usa o cadastro próprio de folha, por isso `parse_santander_account_return()` continua restrito a fornecedores `C/20` e `C/23`. `parse_santander_return()` também despacha a folha. Mesmo em produção, `is_settled` permanece `False`: não há baixa automática, cancelamento ou confirmação de aceite até existir retorno real homologado do convênio. [Manual Santander Folha CNAB 240 v12.1](https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf) · [Testes posicionais](tests/test_pagfor_santander_payroll_return.py)

**Segmento B convencional configurável.** Para substituir esse B neutro, envolva o pagamento em conta em `SantanderConventionalSegmentBPayment`. Para conta, a tupla aceita zero, um ou vários `SantanderConventionalSegmentB`: `()` omite B explicitamente; cada B adicional vem após A, antes de C quando a TED usa conta de pagamento, e só aumenta a contagem física do lote — não o valor financeiro. O B recebe CPF/CNPJ, `PostalAddress`, vencimento, valor, abatimento, desconto, juros, multa e unidade gestora.

```python
from datetime import date
from decimal import Decimal
from pagfor import SantanderConventionalSegmentB, SantanderConventionalSegmentBPayment, PostalAddress

pagamento_com_b = SantanderConventionalSegmentBPayment(
    payment=pagamento_em_conta,
    segments_b=(SantanderConventionalSegmentB(
        tax_id="12345678000195",
        address=PostalAddress("Rua Exemplo", "42", "Fortaleza", "60000000", "CE"),
        due_date=date(2026, 12, 20),
        amount=Decimal("123.45"),
        credit_history_code=183,
    ),),
)
```

`credit_history_code` é opcional e aceita estruturalmente um inteiro de `0` a `9999` apenas em crédito em conta ou poupança. Ele grava quatro dígitos em B.226–229 e `0` em B.230, conforme o manual Santander; não pode ser combinado com `government_unit_code` diferente de zero. Use um código previsto pelo banco e confirme que a opção de histórico do arquivo está habilitada no convênio. Sem esse campo, a unidade gestora mantém a serialização legada do ACBr em cinco posições, que difere do manual e exige confirmação do convênio.

O wrapper vale somente para `AccountPayment`, não para Pix. Também pode ser usado como `original_payment` de `SantanderScheduleInstruction` nas rotas de manutenção já aceitas. A soma de A, B e C não pode ultrapassar 99.999 detalhes físicos; a biblioteca não divide o lote. A aceitação precisa de homologação no convênio Santander. [Manual Santander v11.7, segmento B](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=11) · [Escritor B Santander no ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_santander_credit_history.py)

**Retenções no segmento C.** Envolva o pagamento em `SantanderRetentionPayment(payment, retentions)`, com uma tupla não vazia de `Cnab240Retention`. O pagamento-base pode ser um `AccountPayment` convencional ou um `SantanderConventionalSegmentBPayment`: A vem primeiro, os B configurados vêm em seguida e cada C de retenção é anexado ao final, com sequencial físico próprio. Os C contam nos trailers, mas não alteram o valor financeiro do lote. A rota aceita somente conta corrente (`account_type=None` ou `"01"`) nas formas `01` e `03`; conta de pagamento, poupança, Pix e manutenção são rejeitados para não confundir esse C com o C contratual de conta de pagamento. No retorno C/20 das formas 01/03, `parse_santander_account_return()` expõe todos os C em `payment.retentions` e `payment.raw_c_complements`, sempre com `is_settled=False`; a confirmação exige arquivo real homologado. O ACBr serializa o C genérico após A/B, mas o manual público Santander não confirma esse perfil de retenções: homologue uma remessa aceita pelo convênio antes de produção. [Escritor Santander no ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas) · [C genérico do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_santander.py)

**OP/Recibo.** Use `SantanderOrderPayment` em um lote exclusivo para gerar `033/C/20/10/031` com A+B obrigatórios. Informe um `IdentifiedParty` com CPF/CNPJ válido, agência de saque de exatamente cinco dígitos, data, valor e referência. A agência `"00000"` disponibiliza o saque em toda a rede; outra agência só restringe o saque se o convênio tiver trava de agência. `receipt_message` ocupa A.178–217; endereço, vencimento e os valores documentais de B são opcionais. Como o manual só define a agência para OP, A.30–43 é emitido com conta zerada e DVs em branco: esta convenção exige homologação explícita do convênio antes de produção. O retorno `C/20/10/031` é lido com A/B e Z quando presente exclusivamente para conferência: `is_settled` permanece `False`, inclusive em produção. Para bloquear, desbloquear ou solicitar exclusão, envie `SantanderScheduleInstruction` com a OP original, Nosso Número e ação `block`, `unblock` ou `cancel`; use um lote exclusivo para as instruções. A instrução 99 da exclusão segue o ACBr e precisa ser homologada no convênio. [Manual Santander v11.7, OP e A/B](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=9) · [Testes posicionais](tests/test_pagfor_santander_order_payment.py)

```python
from datetime import date
from decimal import Decimal
from pagfor import IdentifiedParty, SantanderOrderPayment

op = SantanderOrderPayment(
    beneficiary=IdentifiedParty("Favorecido", "52998224725"),
    withdrawal_branch="00000",  # toda a rede Santander
    payment_date=date(2026, 12, 18), amount=Decimal("123.45"), reference="OP-100",
    receipt_message="RETIRE COM DOCUMENTO",
)
```

**Arquivo multilote.** Use `SantanderPagForGenerator().generate_batches((remessa_conta, remessa_boleto, remessa_guia))` para reunir até 9.998 lotes já válidos em um arquivo. Cada `PaymentRemittance` continua homogênea e usa suas próprias forma, serviço, detalhes e total; todas precisam compartilhar empresa, NSA (`sequence`), data/hora de geração e ambiente. A biblioteca valida todos os lotes antes de montar os bytes, renumera os lotes de `0001` a `9998` e recalcula o trailer de arquivo. `generate_batches((remessa,))` preserva exatamente os bytes de `generate(remessa)`. Não misture cabeçalhos contratuais diferentes; homologue a combinação de lotes no convênio Santander. [Estrutura e trailer CNAB Santander](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=3)

| Modalidade do lote | Forma | Dados de `AccountPayment` |
| --- | --- | --- |
| Crédito em conta Santander | `01` | Banco `033`, câmara `000`. Omita `transfer_method` e `transfer_code`. |
| Crédito em conta-poupança Santander | `05` | Banco `033`, `BankAccount.account_type="03"` e câmara `000`. Omita `transfer_method`, `transfer_code` e `ispb`. |
| TED CIP | `03` | Outro banco, câmara `018`, `transfer_method="TED"` e finalidade de cinco dígitos. |
| TED para conta de pagamento | `03` | Outro banco, câmara `018`, `transfer_method="TED"`, `account_type="02"` e `payment_account_number` numérico de 20 posições. |
| DOC histórico | `03` | Outro banco, câmara `700`, `transfer_method="DOC"` e finalidade de dois dígitos. |

O crédito em conta-poupança é somente inclusão interna em lote exclusivo da forma `05`; não misture com `01` e não o use para bloqueio, desbloqueio ou outra manutenção. O retorno existente pode ser lido para conferência, mas a remessa exige homologação do convênio Santander. [G002](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=39)

Para TED a uma poupança de outro banco, informe `account_type="03"` no favorecido. A remessa usa a forma `03` e o retorno com `PP` permanece para conferência. [Uso e homologação](docs/pagfor-santander-ted-poupanca.md)

Use `test_mode=False` e confirme o procedimento de homologação do seu convênio. Quando o convênio usa o sequencial para teste, o banco trata as sequências de 1 a 10 como teste e as seguintes como produção. A homologação Santander está pendente. [Manual de pagamento a fornecedores Santander, notas G009 e G010](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-de-arquivos-1/17-10-26_171722_258-37-pagamento%2Ba%2Bfornecedores%2Blayout%2Bcnab%2B240%2B-%2Bv10.pdf)

**TED por ISPB.** Para instituição sem COMPE, informe `clearing_house_code="888"`, banco `000` e `ispb` no pagamento. O segmento B leva o ISPB e o retorno fica para conferência. A convenção precisa de homologação. [Uso e limites](docs/pagfor-santander-ted-ispb.md)

**TED para conta de pagamento.** A conta tipo `"02"` gera o lote exclusivo `C/23/03/031`, com A/B/C por padrão. Não reutilize `account_number`: informe o número de 20 dígitos em `BankAccount.payment_account_number`. A.24–43 fica zerado/em branco e C.128–147 recebe a conta de pagamento. Com o B neutro padrão, cada TED ocupa A/B/C e o lote comporta até 33.333 guias; ao usar `SantanderConventionalSegmentBPayment`, a contagem real de A, B(s) e C continua limitada a 99.999 detalhes. TED convencional `C/20`, DOC, Pix e manutenção são rejeitados nessa rota. A câmara `888` também pode ser usada com ISPB da instituição. [TED por ISPB](docs/pagfor-santander-ted-ispb.md) O leiaute é documentado pelo Santander, mas o convênio ainda precisa ser homologado antes de produção. [Manual Santander v11.7, conta de pagamento](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=11)

**Retorno em conta.** `parse_santander_account_return(content, production=False)` lê os bytes de um retorno Santander `060`, com lotes `C/20` versão `031` (formas `01`, `03`, `05`, `10` e `45`) e `C/23/03/031` para conta de pagamento; ele não aceita a folha `C/30`. A OP/Recibo `10` lê A/B e Z quando presente exclusivamente para conferência, sem baixa automática. O A expõe as referências da empresa e do banco, ambas com até 20 caracteres, além das datas e dos valores previstos e efetivos. Se presentes, B preserva os dados do favorecido e Z expõe a autenticação de 64 caracteres e o protocolo de 25. B pode ser omitido ou repetido: o primeiro permanece em `raw_b_complement`, todos ficam em `raw_b_complements`, e repetição mantém o lançamento para conferência (`is_settled=False`). No serviço 23, C é obrigatório; `credited_payment_account` expõe C.128–147 e `raw_c_complement` preserva o C. O leitor vincula os complementos ao A anterior na sequência física do lote. [Manual Santander v11.7, seções 3.1 e 3.2](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=8)

```python
from pathlib import Path
from pagfor import parse_santander_account_return

retorno = parse_santander_account_return(Path("pagamentos.ret").read_bytes(), production=True)
for lote in retorno.batches:
    for pagamento in lote.payments:
        print(pagamento.our_number, pagamento.effective_amount, pagamento.is_settled)
```

Informe `production=True` somente quando a origem confirmar um retorno de produção. A baixa das formas `01/03/05` de C/20 exige inclusão liberada, ocorrência `00`, convênio identificado, referências preenchidas, Nosso Número único no arquivo, DV da conta de crédito, datas e valores compatíveis e total do lote conferido. Se houver B, o documento deve ser compatível com o tipo de inscrição. A baixa de TED exige CPF/CNPJ no B, câmara `018` ou `810` e indicador `N` ou em branco, conforme o padrão do Santander. `C/23` e OP/Recibo `C/20/10` nunca recebem baixa automática nesta versão, inclusive com ocorrência `00`: use-os para conferência até homologar retorno real. TED judicial, TED para instituição financeira, câmara `888`, Pix da forma `45`, estornos, exclusões e divergências ficam para conferência. O leitor rejeita lotes de outras famílias e complementos fora de ordem. [Manual Santander, notas G003/G014/G017/G023/G029](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=39)

Para boletos, passe `BoletoPayment` com o código de barras em reais de 44 dígitos, `payer_reference` de até 20 caracteres e `our_number=""`. As formas `30` (Santander) e `31` (outros bancos) usam lote `030`, com J e J52 para cada boleto. O J52 aceita `sacador_avalista` opcional. As partes usam CPF ou CNPJ numérico.

Para transferir por chave Pix Santander, passe objetos `PixTransferPayment` com `Beneficiary` informando nome, CPF/CNPJ e conta de crédito. O adaptador gera os segmentos A/B com serviço `20`, forma `45`, câmara `009` e lote `031`. A tabela de A identifica o banco do favorecido como obrigatório. A geração somente com chave e documento depende de confirmação do banco sobre o preenchimento de A. [Manual Santander v11.7, pp. 14–16 e nota G003](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=15)

Use telefone, e-mail, CPF/CNPJ ou chave aleatória em `pix_key`. O gerador grava a chave nas posições 128–226 de B e valida que a chave CPF/CNPJ corresponde à inscrição do favorecido. A forma `45` por chave aceita `message` de até 60 caracteres e reserva o campo do TXID em branco. No Pix, os CNPJs da empresa e do favorecido também podem seguir o formato alfanumérico, com 12 letras maiúsculas ou dígitos e dois dígitos finais. [Manual Santander, notas G032–G035 e G042](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=48)

**TED judicial Santander.** Envolva o `AccountPayment` em `SantanderJudicialTedPayment(payment, process_number, defendant_tax_id)`: informe TED, finalidade `00012`, processo com 18 dígitos e CPF/CNPJ do executado. O arquivo grava a identificação judicial no A e `J` no B. São aceitas as câmaras `018`/`810` com COMPE ou `888` com banco `000` e ISPB; agência e conta podem ser omitidas juntas. O retorno expõe `payment.judicial` para conferência, sem baixa automática. A convenção de banco `000` com ISPB e a omissão de conta exigem homologação; manutenção não está implementada nesta modalidade. Exemplo: `python examples/generate_pagfor_santander.py --ted-judicial ted_judicial.rem`. [Manual Santander, G016 e G029](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=45)

**Pix por dados bancários (B05).** Para `PixTransferPayment` com `pix_key=None`, informe `Beneficiary` com nome, CPF/CNPJ e `BankAccount`. Pela rota COMPE, use o código de banco de três dígitos diferente de zero; o A usa câmara `009`, banco em A.21–23 e B.233–240 zerado. Pela rota ISPB, informe `bank_code="000"` e `ispb` com exatamente oito dígitos: o A continua na câmara `009`, mantém `000` em A.21–23 e usa agência/conta em A.24–43; o ISPB ocupa B.233–240. Não misture COMPE diferente de zero com `ispb`, nem deixe `bank_code="000"` sem ISPB. Conta corrente (`account_type=None` ou `"01"`) mantém B.128–226 em branco; a poupança (`"03"`) usa agência/conta, `PP` em A.225–226 e `03` em B.128–129. A conta de pagamento (`"02"`) exige `payment_account_number` numérico de 20 posições: o lote continua `C/20/45/031`, com A.24–43 zerado/em branco, B.128–129 igual a `02` e C.128–147 com o número da conta, inclusive na rota ISPB. Cada conta de pagamento gera A/B/C, enquanto corrente e poupança geram A/B; os tipos podem coexistir até 99.999 detalhes físicos (33.333 Pix exclusivamente de conta de pagamento). `message` é opcional e ocupa B.68–127; `pix_txid` deve ficar vazio. Pix por chave continua sem suporte a `account_type="02"`. Homologue o convênio Santander antes de produção. [Manual Santander v11.7, Pix por dados bancários e notas G032–G035](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=47)

Para QR Pix, use `BoletoPayment` com `barcode=""`, `our_number=""` e valores zero em `title_amount`, `discount` e `addition`. Em `pix_key`, informe a chave do QR estático ou a URL do QR dinâmico no formato do BR Code (`dominio/caminho`). Omita `pix_txid` e `sacador_avalista`. Use `due_date=None` para enviar vencimento zerado. A forma `47` usa lote `031` e um par J/J52 Pix por cobrança. Informe `payment_amount` positivo para indicar o valor a pagar. **No QR dinâmico, passar zero autoriza o banco a pagar o valor registrado pelo emissor.** O ACBr grava brancos nas posições 223–224 do J, onde a tabela de QR dinâmico do manual indica zeros. Valide essa diferença na homologação. [Manual Santander, seções 3.2.1 e 3.4 e notas G036–G041](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf)

No QR dinâmico, use `beneficiary=IdentifiedParty("Nome do recebedor", "")` para omitir o documento conforme a nota G040. O gerador grava zeros nas posições 76–91 do J52 e preserva o nome nas posições 92–131. Para conferir o CPF ou CNPJ no pagamento, informe o documento. No QR estático e no boleto, o documento do recebedor é obrigatório. Nos pagamentos por QR Pix, o adaptador aceita somente CPF e CNPJ numéricos. No boleto convencional, também aceita CNPJ alfanumérico nos campos revisados.

```bash
python examples/generate_pagfor_santander.py --boleto boletos_santander.rem
python examples/generate_pagfor_santander.py --pix qr_santander.rem
python examples/generate_pagfor_santander.py --pix-ispb pix-ispb_santander.rem
python examples/generate_pagfor_santander.py --folha folha_santander.rem
python examples/generate_pagfor_santander.py --concessionaria contas_santander.rem
python examples/generate_pagfor_santander.py --fgts fgts_santander.rem
python examples/generate_pagfor_santander.py --gare-sp gare_sp_santander.rem
```

Para incluir contas de concessionárias e tributos com código de barras, envie um lote de `ConcessionPayment`. Cada pagamento gera um segmento O no serviço `22`, forma `11`. Informe o código de arrecadação de 44 dígitos iniciado por `8`, o nome da concessionária ou órgão público, vencimento, data de pagamento, valor e referência da empresa de até 20 caracteres. Deixe `our_number` vazio. A validação do código verifica formato e comprimento.

**FGTS (O + W1).** Para guias do convênio Caixa `0181`, envie um lote exclusivo de `FGTSPayment`. Cada guia gera O seguido de W1 no lote `C/22/11/010`; aceite somente as receitas `418`/`0418` e `604`/`0604`. O W1 grava receita `000000`, CNPJ com tipo `02` ou CEI com tipo `04` completado a 14 posições. O código óptico deve ter 44 dígitos e começar por `85` (segmento `5`). O indicador `6` usa DAC geral módulo 10 e o `8` usa módulo 11. O valor em centavos no código deve ser igual ao valor da guia. As receitas `0418` e `0604` exigem o convênio `0181` no código. Informe vencimento, data, valor, referência, inscrição, identificador FGTS, lacre e DV; `our_number` deve ficar vazio. Cada guia ocupa dois detalhes físicos, mas apenas O compõe o total financeiro, portanto o lote comporta no máximo 49.999 guias. No retorno, W19/01 é estruturado em `fgts_w1_complements`, sem remover `raw_w_complements`; não há baixa automática de retorno W/FGTS. Bloqueio e desbloqueio estruturais exigem perfil explícito e homologação. [Manutenção FGTS](docs/pagfor-santander-fgts-manutencao.md) · [Manual Santander v11.7, seção 3.6 e W1](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=30)

O `ConcessionPayment` legado permanece na versão de lote `030` do ACBr para a forma `11`; a aceitação desse perfil também depende de homologação com o banco. [Manual Santander, seção 3.6](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=33)

Para guias federais sem código de barras, envie um lote homogêneo de `GpsPayment`, `DarfPayment` ou `DarfSimplesPayment`. GPS e DARF normal usam, respectivamente, as formas `17` e `16`; o DARF Simples reproduz o perfil ACBr N3, forma `18`, receita fixa `6106  ` e lote `C/22/18/030`. O N3 preserva referência e Nosso Número, recebe período em `DDMMAAAA`, receita bruta, percentual, principal, multa e juros; informe `due_date=None`, pois não existe vencimento no registro. A manutenção estrutural exige `acbr_compatibility=True` e homologação; não há baixa automática, e o retorno `C/22/18/030` é lido somente para conferência. [Detalhes](docs/pagfor-santander-manutencao-tributos-historicos.md)

O manual público Santander v11.7 não lista a forma `18` ou DARF Simples: nele, N3–N5 são tributos veiculares. Portanto, a remessa N3 é **compatibilidade com ACBr, não confirmação de aceitação pelo Santander**. Só a use em produção após o convênio aceitar uma remessa homologada. GPS/DARF normal também reproduzem o ACBr (receita de quatro dígitos mais dois brancos e N003 CNPJ `01`/CPF `02`), embora o manual liste lote `010` e N003 invertido. [Escritor Santander do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L97-L116) · [Manual Santander, seção 3.5](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=26)

**GARE-SP (N4, perfil ACBr histórico).** A versão 11.7 do manual Santander informa a exclusão do serviço GARE-ICMS/DR/ITCMD-SP. O gerador conserva o perfil ACBr para compatibilidade, sem comprovação de aceite atual; confirme a disponibilidade e o leiaute com o banco antes de usá-lo. O perfil gera lote exclusivo de `GareSpPayment`: ICMS usa `C/22/22/030`, DR usa `C/22/23/030` e ITCMD usa `C/22/24/030`. Informe receita, contribuinte, vencimento, inscrição estadual, etiqueta, referência, parcela, valores e data de pagamento. O N4 segue o escritor genérico do ACBr, que grava multa em 202–215 e juros em 216–229, na ordem inversa do padrão FEBRABAN; confirme as posições com o banco. `our_number` é preservado; `receipt_messages` é rejeitado. O retorno N4 do perfil histórico expõe os campos em `gare_sp` e preserva `raw_tax_data` para conferência, com `is_settled=False`; as posições do retorno não foram confirmadas por amostra bancária. O exemplo fictício pode ser gerado com `python examples/generate_pagfor_santander.py --gare-sp gare_sp_santander.rem`. [Manual Santander v11.7, alterações](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=65) · [Padrão FEBRABAN N4](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=41)

**IPVA por RENAVAM.** Envie um lote exclusivo de `IpvaPayment`. O adaptador produz o N3 do manual Santander, serviço `22`, forma `25` e versão `010`, sem reutilizar o complemento N567 de outros bancos. Use `revenue_code=""` ou `"000000"`, `our_number=""`, `due_date=None` e `discount=Decimal("0")`. CPF e CNPJ devem ser válidos e gravam N003 `01` e `02`, respectivamente. Informe RENAVAM antigo de nove dígitos ou novo lógico de onze (aceita a representação física de doze somente se iniciar em zero), UF `SP`, `PR` ou `MG`, município de cinco dígitos, placa `LLLNNNN`, opção de `1` a `8` e valor positivo em centavos.

**DPVAT e licenciamento por RENAVAM.** Cada modalidade exige lote exclusivo e serializador próprio de 240 posições. `DpvatPayment` gera o N4 do manual, em `C/22/27/010`, para SP ou MG com opção fixa `5`. Para DPVAT no PR, envolva a guia em `SantanderDpvatPayment(guia, payment_option="3")` ou `payment_option="4"`: conforme N011, `3` corresponde ao exercício atual ou atual e anteriores, e `4` aos anteriores. A inclusão e as instruções de bloqueio/desbloqueio preservam a opção no segmento N; `DpvatPayment` sem o envoltório continua recusando PR. `LicensingPayment` gera o N5, em `C/22/26/010`, para SP, MG ou PR; `due_date` e `our_number` devem ficar vazios. Em SP/MG a opção é `5`; no PR é `1` ou `2`. A retirada de CRLV é `2` em SP e `0` em MG/PR. Para envio pelos Correios em SP, informe `withdrawal_option="1"` e envolva a guia em `SantanderLicensingPayment(payment=guia, shipping_fee=Decimal("10.00"))`, substituindo a taxa fictícia pelo valor efetivo. O valor da guia e a taxa informada são somados no segmento N e no trailer; a taxa não é discriminada no arquivo. A aplicação chamadora deve informar o valor correto e identificar o licenciamento antecipado, para o qual o manual exige retirada `1`. O gerador rejeita duplicidade de DPVAT por RENAVAM/exercício e de licenciamento por RENAVAM no mesmo lote. O retorno dessas guias é lido para conferência, sem baixa automática. A aceitação em produção depende de homologação do convênio. [Manual Santander v11.7, N3–N5 e notas N003/N008–N015](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=27)

O leiaute de DPVAT não comprova cobrança vigente nem exigibilidade do débito. Considere apenas débitos existentes e confirme a disponibilidade e o aceite do pagamento com o banco.

Para gerar uma remessa fictícia histórica, execute `python examples/generate_pagfor_santander.py --dpvat-pr dpvat.rem`.

**Consulta de tributos veiculares.** Crie um `SantanderVehicleTaxQuery` por veículo e passe uma tupla homogênea em `PaymentRemittance.payments` a `SantanderPagForGenerator().generate_vehicle_tax_query(remessa)`. Informe `tax_kind` (`"IPVA"`, `"DPVAT"` ou `"LICENSING"`), `taxpayer_tax_id`, `taxpayer_name`, `exercise`, `renavam`, `new_renavam`, `state`, `municipality`, `plate`, `payment_option`, `withdrawal_option`, `query_date` e, opcionalmente, `payer_reference`. Informe ao menos um RENAVAM antigo de nove dígitos ou novo de onze; o exercício tem quatro dígitos, o município cinco e a placa segue `LLLNNNN`. A data `query_date` é informada explicitamente pelo chamador para a posição de data do N; essa convenção não comprova que o banco exija uma data de pagamento para consulta. O perfil requer CPF/CNPJ, nome, município e placa mesmo onde a nota N013 não os identifica expressamente como obrigatórios.

O arquivo usa `033/060/C/14/<25|27|26>/010`, um N por consulta, valor e total zerados; não autoriza pagamento. IPVA aceita opções `1`–`8`; DPVAT usa `5` em SP/MG e `3` ou `4` no PR; licenciamento usa `5` em SP/MG e `1` ou `2` no PR. Para licenciamento, `withdrawal_option` é `1` ou `2` em SP e `0` em MG/PR; nos demais, deixe vazio. As notas N011 e N013 do manual contradizem-se na atribuição das opções de PR: este perfil segue N011 e exige confirmação do convênio. `parse_santander_tax_return` lê o retorno de consulta apenas para conferência, sem baixa automática. A aceitação e o retorno reais dependem de homologação Santander. Exemplo fictício: `python examples/generate_pagfor_santander.py --consulta-veicular consulta.rem`. [Manual Santander, N011–N013](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=58)

**Manutenção de guia veicular.** Use `SantanderTaxScheduleInstruction` com o `IpvaPayment`, `DpvatPayment`, `SantanderDpvatPayment` ou `LicensingPayment` original e o Nosso Número devolvido pelo banco. `action="block"` grava `510`; `action="unblock"`, `511`; e `action="cancel"`, `999`. A instrução 99 segue o ACBr e requer confirmação do convênio. A instrução conserva a forma e o lote originais (`C/22/25|27|26/010`), todo o conteúdo fiscal, a referência, a data e o valor; troca somente N.06–07 (15–17) e o Nosso Número N.10 (38–57). O lote deve conter uma única modalidade e somente instruções, e o Nosso Número retornado precisa ser significativo e único. A confirmação do banco continua dependente do retorno e da homologação do convênio. [Manual Santander, N e G011/G012/G017](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=27)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `SantanderPagForGenerator().generate(remittance, darj_profile="acbr_compatibility")`. O perfil reproduz a fonte ACBr no envelope `060/C/22/21/030`, com indicador de débito em branco. `parse_santander_tax_return(conteudo, production=True)` lê este retorno para conferência e expõe os campos N8 em `payment.darj`, preservando B, W e Z. DARJ nunca recebe baixa automática: `is_settled` permanece `False`. Não há manutenção; a aceitação da remessa e a confirmação de um retorno real dependem da homologação do convênio. Gere o arquivo fictício com `python examples/generate_pagfor_santander.py --darj-acbr darj_santander.rem`.

## PagFor Sicoob

**Captura DDA.** `parse_sicoob_dda_return()` lê títulos G/H no perfil estrutural do ACBr, com dados brutos para conferência. O envelope do arquivo real ainda precisa ser confirmado com o Sicoob. [Uso e limites](docs/pagfor-sicoob-dda-acbr.md)

`SicoobAccountMessagePayment` acrescenta uma mensagem ao segmento A de pagamentos em conta e folha. Se o retorno contiver essa informação, o lançamento permanece para conferência. [Uso e limites](docs/pagfor-sicoob-mensagem-conta.md)

No Pix Sicoob e Sicredi, `payment_account_number` separado é rejeitado porque esses perfis não o serializam; para a conta de pagamento suportada, informe o número em `account_number` conforme o respectivo leiaute.

**Folha SIAPE.** `SicoobSiapePayrollPayment` acrescenta órgão, UAPG, unidade gestora e situação funcional opcional ao pagamento de folha, inclusive em arquivo multilote. Os campos de retorno ficam disponíveis para conferência; homologue o convênio antes de produção. [Guia Sicoob, G031](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240.pdf/1c857be9-c3a0-64bd-a023-604533f9bf68?download=true&t=1745426919012&version=1.0#page=47)

Em `generate_batches`, informe `payroll_names={2: "Folha"}` para identificar o segundo lote como folha. Os índices começam em 1; a folha usa seu gerador próprio e a combinação com fornecedores depende de homologação do convênio.

**Retorno com vários lotes.** Use `parse_sicoob_return(conteudo, production=True)` para ler conta, folha, boletos, arrecadação e tributos na ordem do arquivo. `batch_types` identifica cada modalidade. Comprovantes e referências da empresa repetidos no arquivo impedem a baixa dos itens envolvidos; Nosso Número continua comparado por modalidade. Pix permanece para conferência. Homologue os retornos com o Sicoob. [Limites da comparação](docs/pagfor-sicoob-retorno-referencias.md)

Para ler retornos de pagamentos em conta, use `parse_sicoob_account_return(conteudo_em_bytes)`. O resultado expõe lotes em `batches` e lançamentos em `batch.payments`, com Seu Número, Nosso Número, CPF/CNPJ, datas e valores previstos e efetivos. O leitor aceita arquivo `087`, lotes `C/20` de fornecedores e `C/30/01` de folha, versão `045`, registros A/B obrigatórios e Z opcional. `batch.service` identifica o serviço; na folha, `batch.payroll_name` expõe o G031. Em Z, `payment.authentication` contém o código e o protocolo. No Pix `45`, `payment.pix` expõe a iniciação, inscrição, TXID, mensagem, chave ou o tipo de conta do B05, sem descartar `raw_b_complement`.

Nos lotes de fornecedores convencionais, o leitor também aceita C de retenções depois de B: `payment.retentions` expõe os campos interpretados e `raw_c_complements` preserva cada complemento. Qualquer C mantém o pagamento para conferência, sem baixa automática; Pix e folha não aceitam C. A posição de conta creditada também fica em `credited_payment_account`; seu significado depende do perfil bancário e de homologação. [Testes](tests/test_pagfor_sicoob_retention_return.py)

O retorno convencional Sicoob também aceita B repetidos em `raw_b_complements`, mantendo o primeiro em `raw_b_complement`. A repetição exige conferência, sem baixa automática; Pix e folha mantêm B único. [Testes](tests/test_pagfor_sicoob_supplier_b.py)

Ao receber um arquivo pelo canal de produção, informe `production=True`. A baixa por `payment.is_settled` exige `00` isolado em A, identidades, datas, valores e totais coerentes. As formas admitidas para baixa são conta corrente `01`, poupança `05` e TED comum `41/43`. `BD` representa agendamento e `PD` indica assinatura pendente. Pix `45`, TED especial e lançamentos com identificadores repetidos ficam disponíveis para conferência; Pix nunca recebe baixa automática nesta rota. A homologação com arquivo real do Sicoob permanece pendente. [Condições para conciliação do retorno](docs/pagfor-cobertura.md#retorno-em-conta-no-sicoob)

Na ocorrência `BS` em transferência não Pix, `requires_statement_review` indica a necessidade de conferir o extrato antes de decidir sobre o pagamento. [Detalhes](docs/pagfor-sicoob-ocorrencia-bs.md)

**TED para poupança externa.** Informe `account_type="03"` no favorecido e os dados da TED. O retorno expõe `purpose_complement="PP"` e permanece para conferência, sem baixa automática. [Uso e homologação](docs/pagfor-sicoob-ted-poupanca.md)

**Retorno de boletos.** Use `parse_sicoob_boleto_return(conteudo_em_bytes, production=True)` para arquivos de produção `087` com lotes de fornecedores `040`. Nas formas `30` e `31`, cada lançamento reúne título, pagador, beneficiário e comprovante. A baixa exige pagamento integral confirmado, J52 de entrada e autenticação Z. Na forma Pix `47`, `payment.pix_j52` expõe pagador, beneficiário, chave ou URL e TXID, preservando também `raw_j52`; ela, complementos J53 e registros com dados insuficientes ficam para conferência. [Guia Sicoob 4.0, títulos de cobrança](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=20) · [Condições de conciliação](docs/pagfor-cobertura.md#retorno-de-boletos-no-sicoob)

**Retorno de arrecadação.** Use `parse_sicoob_concession_return(conteudo_em_bytes, production=True)` para arquivos recebidos em produção no perfil `087/012`, serviço `22`, forma `11`. Cada pagamento expõe código de barras, Seu Número, Nosso Número, ocorrências e os complementos recebidos. Em `tax_complements`, `raw_occurrences` conserva as dez posições do W e `occurrences_valid=False` distingue ocorrência malformada de ocorrência vazia; esse W continua para conferência e não interrompe o próximo pagamento. Em W1 de FGTS (`W19`, tributo `01`), `fgts_w1_complements` expõe sequência, receita, tipo e inscrição do contribuinte, identificador FGTS, lacre, DV e ocorrências, sem remover o W bruto de `tax_complements`. A baixa por `is_settled` exige ocorrência `00` isolada, valor em reais e código de barras coerentes, e autenticação Z vinculada com identificadores únicos. FGTS, qualquer W e perfis especiais ficam para conferência. O padrão `production=False` também mantém os pagamentos para conferência. [Guia Sicoob 4.0, O e Z](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=28) · [Condições de conciliação](docs/pagfor-cobertura.md#retorno-de-arrecadação-no-sicoob)

**Retorno de tributos sem código de barras.** Use `parse_sicoob_tax_return(conteudo_em_bytes, production=True)` para o perfil Sicoob `087`, lote `C/22/012`: GPS/N1 (forma `17`), DARF/N2 (`16`) e DARF Simples legado/N3 (`18`). Cada lançamento preserva Seu Número, Nosso Número, contribuinte, complemento bruto N, ocorrências, guia normalizada, W e comprovante Z. A baixa exige produção, movimento `000`, ocorrência `00` isolada, CPF/CNPJ válido, datas e valores conciliados, total do lote e Z com autenticação e protocolo únicos. W, Z ausente, agendamento (`BD`/`PD`), duplicidade de referência/guia/identidade e dados fiscais fora do perfil ficam para conferência. A homologação com retorno real do banco permanece pendente. [Guia Sicoob 4.0, N e Z](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=29) · [Critérios de conciliação](docs/pagfor-cobertura.md#retorno-de-tributos-no-sicoob)

`SicoobPagForGenerator().generate(remittance)` gera um lote de fornecedores com segmentos A e B por `AccountPayment`, usando o leiaute de arquivo `087` e de lote `045` do ACBr. Informe uma conta Sicoob (`756`) para a empresa e o convênio numérico em `Company.agreement_code`. O gerador completa o convênio com zeros à esquerda até 20 posições. Use uma modalidade por lote.

Nos lotes compatíveis, `payment_indicator` permite informar conta corrente, financiamento ou cartão de crédito, conforme o convênio. Retornos com indicadores `02` ou `03` ficam para conferência. [Uso e limites](docs/pagfor-sicoob-forma-pagamento.md)

Para informar endereço e dados do documento no B, envolva o pagamento em `AcbrSupplierSegmentBPayment(payment, (segmento_b,))`, com uma tupla não vazia de `AcbrSupplierSegmentB`. O CPF/CNPJ deve ser o do favorecido e o vencimento é obrigatório. O CNPJ pode ser alfanumérico nos campos revisados; o formato não valida os dígitos verificadores. O número do endereço é numérico; ISPB e unidade SIAPE não são aceitos nesta opção. Para acrescentar retenções, envolva-a em `AcbrSupplierSegmentCPayment`, gerando A/B*/C*. Homologue o leiaute no convênio. [Manual Sicoob, segmento B](https://www.sicoob.com.br/documents/2066009/200082199/Manual_de_importacao_de_arquivos_CNAB_240%2B5.pdf/f132e689-bd2a-4001-dc57-0ecbe5e0dc78?download=true&t=1716405175833&version=1.0#page=17)

**Folha de pagamento.** Use `SicoobPagForGenerator().generate_payroll(remittance, payroll_name="Folha dezembro")` para gerar um lote exclusivo `087/C/30/01/045`. Informe somente `AccountPayment` de crédito interno: favorecido no banco `756`, câmara `"000"`, sem `transfer_method`, `transfer_code`, ISPB ou complemento exclusivo do BB. O nome da folha ocupa G031 (103–142), é obrigatório, ASCII identificável e tem até 40 posições. O lote aceita até 49.999 pagamentos, gera A+B e não aceita DDA, TED, DOC, Pix, boletos ou tributos. O retorno `C/30/01/045` pode dar baixa sob os mesmos critérios conservadores do crédito interno, incluindo G031 identificável. O manual não documenta cancelamento de folha; por isso, esta rota não cria exclusão. Homologue uma remessa e um retorno reais antes de produção. [Manual Sicoob, capítulo 10](https://www.sicoob.com.br/documents/2066009/200082199/Manual_de_importacao_de_arquivos_CNAB_240%2B5.pdf/f132e689-bd2a-4001-dc57-0ecbe5e0dc78?download=true&t=1716405175833&version=1.0#page=33)

**Arquivo multilote.** Use `SicoobPagForGenerator().generate_batches((remessa_conta, remessa_guia), dda=False)` para reunir até 9.998 lotes válidos no mesmo arquivo. O contexto de arquivo (empresa, NSA, data/hora e ambiente) deve ser igual; os lotes podem usar modalidades distintas, desde que cada um obedeça suas regras atuais. As reservas de trailer de tributos e DARJ são preservadas. Para incluir DARJ, passe `darj_profile="acbr_compatibility"`; o perfil é aplicado aos lotes DARJ e `dda=True` continua incompatível com eles. A montagem é atômica e a homologação da combinação de lotes com o convênio continua obrigatória. [Estrutura e trailers Sicoob](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=9)

| Modalidade do lote | Forma | Dados de `AccountPayment` |
| --- | --- | --- |
| Crédito em conta Sicoob | `01` | Banco `756`, câmara `000`. Omita `transfer_method` e `transfer_code`. |
| Crédito em poupança Sicoob | `05` | Banco `756`, `BankAccount.account_type="03"`, câmara `000`. Omita `transfer_method`, `transfer_code`, ISPB e conta de pagamento. |
| TED para fornecedor de outra titularidade | `41` | Outro banco, câmara `018`, `transfer_method="TED"` e finalidade de cinco dígitos. |
| TED da própria empresa | `43` | Outro banco, câmara `018`, `transfer_method="TED"`, finalidade de cinco dígitos e CPF/CNPJ normalizado do favorecido igual ao da empresa. |
| DOC histórico do ACBr | `03` | Outro banco, câmara `700`, `transfer_method="DOC"` e finalidade de dois dígitos. |

As formas `01`, `05`, `41` e `43` são exclusivas dentro do lote: se houver mais de uma forma, gere uma `PaymentRemittance` para cada uma e una-as com `generate_batches(...)`. A forma `43` é selecionada automaticamente pela inscrição normalizada do favorecido; TED para terceiro continua na forma `41`. A estrutura foi validada por testes sintéticos e ainda exige homologação do convênio Sicoob antes de produção.

Para transferir por chave Pix, passe um lote de `PixTransferPayment` com telefone internacional, e-mail, CPF/CNPJ ou chave aleatória. Use `Beneficiary` com nome, CPF/CNPJ e conta completa. Informe banco, agência, conta, DV numérico da conta e `BankAccount.account_type` igual a `01` (corrente), `02` (pagamento) ou `03` (poupança). O lote usa serviço `20`, forma `45`, versão `045` e câmara `009`. Deixe a mensagem vazia. O banco desconsidera o TXID opcional. Para CPF/CNPJ, informe a mesma inscrição em `pix_key` e `Beneficiary.tax_id`, sem pontuação. São aceitos CPF com 11 dígitos e CNPJ com 14 posições, inclusive alfanumérico em maiúsculas. Preserve os zeros à esquerda.

**Pix por dados bancários (`B05`).** Para iniciar pelo banco, agência e conta do favorecido, informe `pix_key=None`; chave vazia continua inválida. Use o mesmo `Beneficiary` completo e escolha `account_type` `01`, `02` ou `03`. O gerador mantém a forma `45`, a câmara `009` e grava `05 ` no B, o tipo da conta em A.216–217 e B.128–129, TXID opcional de até 35 posições em B.33–67, P012 zerado em B.227–232 e CNAB em branco em B.233–240. Deixe `message=""` e não informe `ispb`; o leiaute Sicoob reserva essa área. B05 pode coexistir com Pix por chave no mesmo lote. A habilitação e a homologação do convênio Sicoob continuam obrigatórias antes de produção. [Guia Sicoob e diferenças em relação ao Delphi](docs/pagfor-cobertura.md#transferência-pix-no-sicoob)

Para boletos em reais, passe um lote de `BoletoPayment` com o código de barras de 44 dígitos. O gerador usa o serviço `20`, o lote `040` e um par J/J52 por boleto. Separe boletos Sicoob (forma `30`) e de outros bancos (forma `31`). O J52 aceita `sacador_avalista=IdentifiedParty(nome, documento)`. Para omitir a referência do sacado ou o nosso número, informe `""`.

Nas formas `30` e `31`, o cabeçalho deixa as posições 223–224 em branco, conforme o escritor ACBr mais recente consultado.

**Pix por QR Code.** Para a forma `47`, informe no mesmo `BoletoPayment` uma chave Pix estática ou localização dinâmica em `pix_key`, um `pix_txid` obrigatório diferente de `***`, código de barras numérico de 44 posições fornecido pela integração e valores nominal e de pagamento positivos; o valor pago precisa ser igual a `title_amount - discount + addition`. Não informe `sacador_avalista`, nem use 44 zeros como sentinela do código de barras. O gerador cria o lote `C/20/47/040`, com o J de inclusão `000` e exclusivamente um J52-Pix de movimento `01`; chave/URL e TXID ocupam as posições 132–210 e 211–240. O cabeçalho mantém 223–230 em branco. O retorno Pix 47 continua apenas para conferência manual; a aceitação da remessa depende de homologação do convênio. [Guia Sicoob 4.0, J e J52-Pix](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=20)

O QR Sicoob aceita CNPJ alfanumérico nos campos de empresa, pagador e beneficiário; a aceitação bancária precisa de homologação. [Detalhes](docs/pagfor-sicoob-ted-poupanca.md)

```bash
python examples/generate_pagfor_sicoob.py --boleto boletos_sicoob.rem
python examples/generate_pagfor_sicoob.py --concessionaria contas_sicoob.rem
python examples/generate_pagfor_sicoob.py --fgts fgts_sicoob.rem
python examples/generate_pagfor_sicoob.py --folha folha_sicoob.rem
python examples/generate_pagfor_sicoob.py --poupanca poupanca_sicoob.rem
python examples/generate_pagfor_sicoob.py --ted-mesma-titularidade ted_propria_sicoob.rem
```

Para contas de concessionárias e tributos com código de barras, passe um lote de `ConcessionPayment`. Cada pagamento gera um segmento O, com serviço `22`, forma `11` e leiaute de lote `012`. Informe os 44 dígitos do código de barras iniciado por `8`, nome da concessionária, vencimento, data de pagamento, valor e referência da empresa. O nosso número é opcional. A validação confere a estrutura do código. [Guia Sicoob, capítulo 9](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=26)

**FGTS (O + W1).** Para guias FGTS, envie um lote exclusivo de `FGTSPayment`. Cada guia gera O seguido de W1 no arquivo `087`, lote `C/22/11/012` e indicador de débito `01`. Aceite somente as receitas `0418`, `0604`, `0327`, `0337` e `0345`; as entradas curtas são normalizadas a quatro dígitos. O campo G013 do O (62–91) fica em branco, independentemente de `concessionaire_name`. O W1 grava receita em quatro posições e dois espaços, CNPJ com tipo `01` ou CEI com tipo `04` completado à esquerda. O código óptico deve ter 44 dígitos e começar por `85` (segmento `5`). O indicador `6` usa DAC geral módulo 10 e o `8` usa módulo 11. O valor em centavos no código deve ser igual ao valor da guia. O convênio no código deve ser `0181` para `0418`/`0604` e `0182` para `0327`/`0337`/`0345`. Informe vencimento, data, valor, referência, inscrição, identificador FGTS, lacre e DV. Cada guia ocupa dois detalhes físicos, mas somente O compõe o total financeiro; o limite é 49.999 guias. `Company.agreement_code` é o convênio Sicoob e não identifica o convênio Caixa `0181`/`0182`. Não há manutenção nem baixa automática de retorno W/FGTS: confira o retorno manualmente. Homologue obrigatoriamente convênio e receitas com o Sicoob antes da produção. [Guia Sicoob, nota G029](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=41)

**DARF com outros identificadores no Sicoob.** Use `DarfContributorPayment` para NIT/PIS/PASEP, CEI, NB, título, DEBCAD ou referência em DARF normal ou Simples. O retorno fica para conferência. [Uso e limites](docs/pagfor-sicoob-darf-contribuinte.md)

**Remessa de tributos sem código de barras.** Passe um lote de `GpsPayment` (forma `17`), `DarfPayment` (`16`) ou `DarfSimplesPayment` (`18`). O arquivo `087` usa lote `C/22/012`, um segmento N por guia e trailer com brancos nas posições 42–230. Informe documentos numéricos da empresa e do contribuinte. Na GPS, `contributor_type` também aceita NIT/PIS/PASEP, CEI, NB, título, DEBCAD e referência; esses tipos ficam para conferência no retorno. CPF e CNPJ continuam exigindo dígitos verificadores válidos. [Tipos e limites](docs/pagfor-sicoob-gps-contribuinte.md) O DARF Simples usa o código legado `6106` e requer `due_date=None`. Para omitir Seu Número ou Nosso Número, passe `""`. [Guia Sicoob 4.0, segmentos N e trailer](https://www.sicoob.com.br/documents/20128/1635942/Guia+de+importacao+de+arquivos+CNAB+240+Piloto.pdf#page=29) · [DAS do Simples Nacional](https://www.gov.br/pt-br/servicos/emitir-das-para-pagamento-de-tributos-do-simples-nacional)

Use `test_mode=False`. A homologação com o Sicoob está pendente. O guia atual do banco removeu o DOC em 2024. [Guia de importação CNAB 240 do Sicoob](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `SicoobPagForGenerator().generate(remittance, darj_profile="acbr_compatibility")`. O perfil reproduz a fonte ACBr em `087/C/22/21/012`, com débito `01` e trailer tributário reservado em branco. `parse_sicoob_tax_return(conteudo, production=True)` lê este retorno para conferência e expõe `payment.darj`; B, W e Z são preservados, inclusive B em `raw_b_complement`. `is_settled` permanece `False` para DARJ. `dda=True` é rejeitado; não há manutenção nem baixa automática. Homologue remessa e retorno do convênio antes de produção. Gere o arquivo fictício com `python examples/generate_pagfor_sicoob.py --darj-acbr darj_sicoob.rem`.

## PagFor Sicredi

**Captura DDA.** `parse_sicredi_dda_return()` lê títulos G/H no perfil estrutural do ACBr, com datas e registros brutos disponíveis para conferência. O envelope do arquivo real ainda precisa ser confirmado com o Sicredi. [Uso e limites](docs/pagfor-sicredi-captura-dda-acbr.md)

`generate_legacy_cancellation` seleciona pagamentos da remessa original 082/042 e preserva seus complementos. O uso depende de homologação. [Uso e limites](docs/pagfor-sicredi-cancelamento-legado.md)

**Mensagens no perfil atual.** Em `generate`, `batch_message` informa a mensagem do lote e `payment_messages` recebe uma tupla de mensagens na ordem dos pagamentos em conta ou Pix. Para multilote, use `batch_messages` e `payment_messages` com uma entrada por lote. Os textos são preservados no cancelamento; homologue com a cooperativa. [Guia Sicredi, G011](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

**Endereços no perfil atual.** Para pagamentos convencionais em conta, OP ou TED, informe `beneficiary_addresses=(endereco, None, ...)` em `generate`, com um `PostalAddress` ou `None` para cada pagamento. Em `generate_batches`, passe uma tupla de endereços ou `None` por lote. O endereço é gravado no segmento B e preservado no cancelamento; a opção não se aplica ao Pix. Homologue com a cooperativa. [Guia Sicredi, segmento B](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

Para informar vencimento e valor do documento no mesmo segmento B, passe `account_documents=(SicrediAccountDocument(due_date=vencimento, document_amount=valor), ...)`, na ordem dos pagamentos. Use `None` para omitir um documento; em multilote, passe uma tupla ou `None` por lote. Os dados são preservados no cancelamento e não se aplicam ao Pix. Valores de documento diferentes do pagamento mantêm o retorno para conferência. Veja `python examples/generate_pagfor_sicredi.py --documento-conta arquivo.rem`.

**Folha com vários lotes.** Use `generate_payroll_batches((remessa_a, remessa_b), operations=("include", "include"))` para reunir lotes de folha no leiaute `082/042`. Para exclusões, use `cancel` em todos os lotes; não misture inclusões e cancelamentos no mesmo arquivo. O limite é de 70 lotes e 10.000 empregados por lote; os lotes devem compartilhar o contexto e referências preenchidas não podem se repetir no arquivo. Homologue o arquivo com a cooperativa. [Manual Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-payroll)

**Arquivo com vários lotes.** Use `SicrediPagForGenerator().generate_batches((remessa_a, remessa_b), layout="current_089", channel="internet")`; para transmissão por VAN, informe `channel="van"`. O limite é de 30 lotes pela internet ou 70 por VAN, com até 10.000 pagamentos em cada lote. As remessas precisam compartilhar o cabeçalho do arquivo e cada lote deve conter uma modalidade compatível. A geração rejeita o arquivo inteiro se algum lote falhar. Referências iguais em lotes diferentes são permitidas: evite duplicidades na integração. Homologue as combinações com a cooperativa. [Guia Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

**Retorno com vários lotes.** Use `parse_sicredi_return(conteudo, production=True)` para ler, na ordem do arquivo, lotes de pagamentos em conta e Pix, boletos e Pix QR, arrecadação e tributos. Os objetos e critérios de baixa de cada modalidade são os mesmos dos leitores especializados. Autenticações ou protocolos repetidos entre modalidades impedem a baixa dos lançamentos envolvidos. Referências repetidas são verificadas dentro de cada modalidade; se a integração usar a referência como chave global, ela também deve verificar duplicidades entre modalidades. A opção `production=True` só deve ser usada para arquivo de produção confirmado; a homologação do retorno real continua necessária.

**Boletos no leiaute atual.** Use `generate(remessa, boleto_layout="current_089_040")` para boletos convencionais das formas `30` e `31` ou Pix QR dinâmico da forma `47`, cada forma em lote próprio. O perfil atual usa J/J52 com movimento `00` no complemento e rejeita vínculo DDA. O perfil legado permanece como padrão. O manual apresenta divergência entre as seções específicas do J52 e a nota geral de movimento: confirme o aceite do `00` na homologação. [Guia Sicredi, seções 5.7 e 5.11](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

**Retorno de boletos.** Use `parse_sicredi_boleto_return(conteudo_em_bytes, production=True)` para arquivos de produção `089`, lote `040`, formas `30` e `31`. O Sicredi usa serviço `03` na remessa e `01` no retorno. Cada item de `resultado.batches[i].payments` reúne código de barras, Seu Número, datas, valores, partes do J52, autenticação e protocolo do Z.

A baixa automática exige confirmação `00`, identificação única e valores conciliados. Agendamentos `BD`, cancelamentos `BF`, títulos com ajustes e lançamentos sem comprovante ficam para conferência. O leitor também preserva o Nosso Número quando vier preenchido. A homologação bancária está pendente. [Guia Sicredi, seções 4.4, 5.6–5.7 e 5.14](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Critérios de baixa](docs/pagfor-cobertura.md#retorno-de-boletos-no-sicredi)

O mesmo leitor aceita Pix QR dinâmico na forma `47`. Cada pagamento expõe `pix_j52`, com as partes, a URL em `pix_location` e o identificador em `pix_txid`; `raw_j52` preserva o complemento recebido. Esses pagamentos ficam sempre para conferência, com `is_settled=False`, até a homologação de retorno real.

**Retorno de tributos.** Use `parse_sicredi_tax_return(conteudo_em_bytes, production=True)` para o perfil atual `748/089`, lote `C/22` versão `012`: forma `17` (GPS/N1), `16` (DARF/N2) e `18` (DARF Simples/N3). Cada pagamento preserva Seu Número, Nosso Número, contribuinte, data, valor, ocorrências, complemento N bruto, comprovante Z e os campos da guia em `payment.guide`.

A baixa é deliberadamente conservadora: requer produção, N com movimento `000` e ocorrência isolada `00`, Z subsequente com autenticação/protocolo, CPF/CNPJ verificável, referência e contribuinte identificáveis, Nosso Número em branco, datas e componentes financeiros coerentes, controles e totais do lote válidos e ausência de colisões de referência, guia, autenticação ou protocolo. O parser rejeita os envelopes legados `082/042`; eles permanecem somente como diagnóstico/documentação, sem baixa automática. A homologação com retorno real segue pendente. [Guia Sicredi, seções 4.4, 5.9 e 5.14](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Matriz e critérios](docs/pagfor-cobertura.md#retorno-de-tributos-no-sicredi)

**Retorno de arrecadação.** Use `parse_sicredi_concession_return(conteudo_em_bytes, production=True)` para o perfil atual `748/089`, lote `C/22/11/012`. Cada item expõe código de barras, concessionária, vencimento, pagamento, valor, referências, reservado, ocorrências e autenticação/protocolo de Z.

A baixa exige produção, O com movimento `000` e ocorrência canônica `00`, referência da empresa identificável, Nosso Número vazio, datas/valor/código de barras coerentes, Z subsequente válido, totais e controles do arquivo/lote corretos. O sem Z, ocorrência ou reservado incomum, identificadores repetidos e guia FGTS continuam disponíveis para conferência, sem baixa. O leitor recusa o perfil legado `082/042` e complementos fora de O/Z; para gerar uma nova inclusão compatível use o perfil explícito `current_089_012` abaixo. A homologação com a cooperativa e um retorno real continuam obrigatórios. [Guia Sicredi, seções 4.3–4.4, 5.8, 5.13–5.14 e G099](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Matriz e critérios](docs/pagfor-cobertura.md#retorno-de-arrecadacao-no-sicredi)

**Cancelar um agendamento.** Passe os bytes da remessa de inclusão aceita pelo Sicredi a `SicrediPagForGenerator().generate_cancellation(original_content, payer_references=("NF-005",), last_file_sequence=80, generated_at=datetime(2026, 12, 11, 16, 30))`. Nesse exemplo, o NSA da exclusão será 81. A seleção usa o Seu Número exatamente como consta no arquivo original. A biblioteca aceita um lote atual de crédito em conta, OP ou TED (`089/045`), de boletos Sicredi ou de outros bancos (`089/040`), de arrecadação O (`089/C/22/11/012`) ou de GPS, DARF e DARF Simples N (`089/C/22/17|16|18/012`). A saída preserva a ordem física, troca apenas `000` por `999` nas posições 15–17 e recalcula sequências, total e trailers. Confira o retorno `BF` para saber se o banco efetuou a exclusão. [Guia vigente, seção 6](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

Para uma inclusão com vários lotes, use `generate_cancellation_batches(original_content, selections=((1, "NF-005"), (2, "NF-008")), last_file_sequence=80, generated_at=data_hora)`. Cada par identifica o número do lote original e a referência no arquivo; o conteúdo inteiro é validado, e somente os pagamentos selecionados são incluídos no arquivo de exclusão. O cancelamento também aceita Pix QR dinâmico `47` e preserva o J52. A escolha por lote e referência é local: confirme com a cooperativa os critérios de identificação e o aceite da exclusão, especialmente para Pix QR.

O Nosso Número deve estar em branco nesses arquivos de remessa. Em O e N, o Seu Número é opcional na inclusão, mas precisa estar preenchido, alinhado e ser único quando for selecionado para exclusão; itens não selecionados podem mantê-lo em branco. A exclusão O aceita somente O isolado com código de barras de 44 dígitos iniciado por `8`; a exclusão N aceita somente uma guia N1/N2/N3 isolada, com data, valor e complemento fiscal coerentes. W, Z, FGTS e complementos físicos de N são recusados. As inclusões legadas `082/042` não são convertidas: gere uma nova inclusão com `concession_layout="current_089_012"`. A homologação do procedimento com a cooperativa continua pendente. [Perfis e referências da manutenção](docs/pagfor-cobertura.md#cancelamento-de-pagamentos-em-conta-e-boletos-no-sicredi) · [Exclusão de arrecadação](docs/pagfor-cobertura.md#exclusão-de-arrecadação-no-sicredi) · [Exclusão de tributos](docs/pagfor-cobertura.md#exclusão-de-tributos-federais-no-sicredi)

`SicrediPagForGenerator().generate(remittance)` gera, por padrão, um lote legado de fornecedores do banco `748`, com um par de segmentos A e B por `AccountPayment`, nas versões `082/042` do ACBr. Informe o convênio fornecido pela cooperativa em `Company.agreement_code`. No perfil legado ele ocupa 20 posições, com espaços à direita. A referência do pagamento aceita até 16 caracteres ASCII.

No perfil legado, `AcbrSupplierSegmentBPayment` permite informar dados adicionais e múltiplos segmentos B, inclusive em combinação com retenções C. O aceite depende de homologação. [Uso e limites](docs/pagfor-sicredi-segmento-b-legado.md)

Para conferir retornos legados use `parse_sicredi_legacy_account_return(conteudo)` para A/B/C/Z de conta e Pix por transferência, ou `parse_sicredi_legacy_boleto_return(conteudo)` para J/J52 de boletos e Pix QR. Ambos recebem os bytes do arquivo e nunca determinam a baixa. O retorno de boletos usa serviço 01, embora a remessa use 03. No Pix por transferência o segmento B é preservado nos complementos, sem interpretar a chave; no Pix QR o J52 preserva chave e TXID. A combinação legada 082/042 com Pix QR é compatibilidade estrutural com a remessa existente; não comprova aceite ou retorno efetivo do banco. Os leitores precisam ser homologados com arquivos reais do convênio. [Manual Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Testes](tests/test_pagfor_sicredi_legacy_returns.py)

`parse_sicredi_legacy_return(conteudo)` também lê, em um único arquivo 082/042, lotes separados de conta, boletos, arrecadação e tributos. `batch_types` identifica cada modalidade e `batch_total_matches` compara o total recebido. Esta leitura mista é estrutural, não faz baixa automática e precisa de homologação com retorno real. [Testes](tests/test_pagfor_sicredi_legacy_mixed_return.py)

**Folha salarial.** Use `SicrediPagForGenerator().generate_payroll(remittance)` para gerar um lote exclusivo `748/082/C/30/01/042`. Cada `AccountPayment` cria A+B para um empregado com `Beneficiary`, CPF de 11 dígitos, conta `748`, câmara `"000"`, sem modalidade de transferência, finalidade, ISPB, conta de pagamento ou poupança. O convênio ocupa A/headers 33–39 e a referência é opcional; se informada, deve ter até 20 posições ASCII imprimíveis, ser identificável, alinhada à esquerda e única no arquivo. O lote comporta até 10.000 empregados. O modelo não identifica se a conta foi aberta como conta salário: confirme isso com a cooperativa na homologação.

As opções `batch_message`, `payment_messages` e `beneficiary_addresses` permitem informar mensagem do lote, uma mensagem por empregado e endereços opcionais no B. Em cancelamentos, reenvie as opções usadas na inclusão para preservar esses dados. No multilote, informe as opções correspondentes a cada lote. O retorno expõe as mensagens recebidas para conferência. [Guia de folha Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-payroll)

Para excluir pagamentos ainda não debitados, envie somente os empregados selecionados numa nova `PaymentRemittance`, com NSA e `generated_at` novos, a `generate_payroll_cancellation(remittance)`. A saída tem o mesmo perfil e muda A.15–17 de `000` para `999`; B, valores e totais são gerados a partir dos dados reenviados. Para importar o retorno de folha, use `parse_sicredi_payroll_return(conteudo, production=True)`: ele aceita somente `082/C/30/01/042`, preserva A/B/Z, autenticação, protocolo e ocorrências para conciliação. Até haver uma amostra real homologada, `is_settled` permanece `False`, inclusive em produção. `parse_sicredi_account_return()` continua exclusivo do perfil atual `089/C/20/*/045`. Homologue inclusão, exclusão e retorno reais antes de automatizar qualquer baixa. [Manual de folha Sicredi v10.1](https://www.sicredi.com.br/media/produtos/filer_public/2025/03/06/manual_folha_de_pagamento_cnab_240_v10_1.pdf) · [Exemplo](examples/generate_pagfor_sicredi.py)

Na seleção parcial, a API renumera os detalhes a partir de `00001`, inclusive no B. O guia exige sequência contínua e também diz que o B não deve ser alterado; confirme com a cooperativa a regra aplicável ao cancelamento parcial. A API recebe os dados novamente e não compara o B com o arquivo enviado: cabe à integração preservar o conteúdo original.

| Modalidade do lote | Forma | Dados de `AccountPayment` |
| --- | --- | --- |
| Crédito em conta Sicredi | `01` | Banco `748`, câmara `000`. Omita `transfer_method` e `transfer_code`. |
| TED para fornecedor | `41` | Outro banco, câmara `018`, `transfer_method="TED"` e finalidade de cinco dígitos. |
| DOC histórico | `03` | Outro banco, câmara `700`, `transfer_method="DOC"`, finalidade de dois dígitos e valor inferior a R$ 5.000,00. |

Use uma modalidade por lote e `test_mode=False`. O suporte a DOC reproduz o leiaute histórico. A homologação com a cooperativa está pendente. [Documentação PagFor do Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Manual com o leiaute histórico de DOC](https://www.sicredi.com.br/media/produtos/filer_public/2024/09/12/manual_pagamentos_cnab_240_v34.pdf#page=32)

**Pagamentos atuais em conta.** Chame `SicrediPagForGenerator().generate(remittance, account_layout="current_089_045")` para um lote homogêneo de `AccountPayment` no arquivo `089`, lote `C/20/<01|10|41>/045`, ou de `PixTransferPayment` em `C/20/45/045`; cada item cria A+B. O crédito em conta (`01`) exige banco `748`, câmara `"000"`, sem `transfer_method`, finalidade ou ISPB; a conta Sicredi tem no máximo seis dígitos significativos. A TED COMPE (`41`) exige banco externo, câmara `"018"`, `transfer_method="TED"`, finalidade numérica oficial de cinco posições e `ispb=None`. A TED por ISPB mantém forma `41`, banco/agência/conta externos no A, usa câmara `"888"` e um `ispb` numérico de oito posições diferente de zero em B.233–240; não misture ISPB à câmara `018`. Por paridade com o ACBr, `00000000` não entra nessa rota; para Banco do Brasil, use COMPE `001` e câmara `018`. A OP à disposição (`10`) continua com `transfer_method="OP"`, câmara `"000"`, sem finalidade ou ISPB e limite de R$ 10.000,00 por item. Pix usa câmara `009`, aceita as iniciações `01`–`05` detalhadas abaixo e não pode compartilhar lote com conta, TED ou OP. DOC não entra no perfil atual. A referência empresarial é obrigatória, aceita 1–20 caracteres ASCII, começa no primeiro caractere e não pode ser formada apenas por zeros. O lote aceita até 10.000 itens; o convênio da empresa ocupa 33–36 e os campos 37–52 ficam em branco. O modo padrão continua no legado `082/042` e não aceita OP. [Guia Sicredi, G015](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Escritor ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas)

Para crédito, TED e OP, informe conta corrente (`account_type` ausente ou `"01"`). Conta de pagamento, poupança e o complemento exclusivo do BB são rejeitados nessas rotas, pois não são representados no perfil atual. A iniciação Pix por dados bancários tem validação própria, descrita abaixo.

Use `generate_cancellation()` com as referências originais para reemitir somente A/B selecionados com movimento `999`; o arquivo de origem precisa ser uma inclusão atual aceita, e o novo NSA e horário precisam ser posteriores aos da inclusão. Isso inclui Pix `45` e TED por ISPB: o A passa a `999` e o B, inclusive B.233–240, é preservado. `parse_sicredi_account_return()` lê `C/20/01|10|41|45/045` em grupos A/B/Z. No Pix, `payment.pix` expõe iniciação, TXID, mensagem/chave ou ISPB/tipo de conta; B inválido é preservado em bruto e nunca recebe baixa. A baixa só ocorre com `production=True`, controles físicos, valores, datas, ocorrências, A/B/Z e autenticação válidos; no Pix exige ainda câmara `009`, destino canônico para B01–B04 ou banco/agência/conta identificáveis para B05. A do Pix por chave pode trazer dados do favorecido e B05.63–67 é livre, mas ambos só são aceitos para leitura/cancelamento e bloqueiam baixa automática. Na TED, exige câmara `018` com B.233–240 em branco, ou `888` com ISPB não zerado, e finalidade reconhecida. Manutenção, reagendamento e alteração de valor continuam fora do perfil. Antes de produção, homologue uma remessa e um retorno reais do convênio Sicredi. [Guia Sicredi, seções 4.3–4.4, 5.1–5.5 e G013–G016](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Cobertura e limitações](docs/pagfor-cobertura.md#remessa-atual-de-pagamentos-em-conta-no-sicredi)

Gere uma remessa estrutural para validação com `python examples/generate_pagfor_sicredi.py --ted-ispb ted-ispb_sicredi.rem`. A homologação do convênio é obrigatória antes de produção.

**Pix por chave (`01`–`04`).** Monte um lote com até 10.000 objetos `PixTransferPayment` e passe a remessa ao gerador Sicredi. Use `IdentifiedParty` ou `Beneficiary` com o nome do favorecido. No perfil atual `089/045`, telefone, e-mail e chave aleatória aceitam `tax_id=""`; o retorno fica para conferência, sem baixa automática. No perfil legado e para chave CPF/CNPJ, informe a inscrição. O par A/B sai no serviço `20`, forma `45`, câmara `009`. Informe `pix_key` com telefone (`01`), e-mail (`02`), CPF/CNPJ (`03`) ou chave aleatória (`04`). Para CPF/CNPJ, o Sicredi usa a inscrição do favorecido em B e exige espaços no campo da chave. Os demais tipos usam a chave nas posições 128–226. Com `account_layout="current_089_045"`, A preserva os dados de conta de um `Beneficiary` ou zera o destino para `IdentifiedParty`, com referência de 1–20 posições em 74–93 e arquivo/lote `089/045`; sem a opção, permanece o perfil legado `082/042`. Dados de conta no Pix por chave mantêm o retorno para conferência. [Guia Sicredi, seção 5.5 e nota G024](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Uso sem documento](docs/pagfor-sicredi-pix-sem-documento.md)

No Sicredi, informe o telefone com `+`, dois dígitos de país, dois de DDD e nove de celular. O e-mail deve ter domínio e sufixo, como `contato@example.com`. No perfil legado ou no Pix `05`, quando o DV da conta é omitido, o gerador grava zero na posição 42 de A. Os campos opcionais `pix_txid` e `message` admitem até 30 e 65 posições, respectivamente.

No Pix por chave do perfil atual, a conta opcional em `Beneficiary` deve omitir `account_type` e `payment_account_number`, pois não há posições próprias para esses campos nessa modalidade.

```python
from datetime import date
from decimal import Decimal
from pagfor import IdentifiedParty, PixTransferPayment

pagamento = PixTransferPayment(
    beneficiary=IdentifiedParty("Fornecedor Exemplo", "12345678000190"),
    payment_date=date(2026, 12, 18),
    amount=Decimal("150.09"),
    reference="NF-32",
    pix_key="financeiro@example.com",
    pix_txid="NF32",
)
```

**Pix por dados bancários (`05`).** O argumento `pix_key` é obrigatório no construtor de `PixTransferPayment`. Passe `pix_key=None` explicitamente para selecionar esta iniciação no Sicredi. O serviço e a forma continuam `20/45`. Use `Beneficiary` com CPF/CNPJ e `BankAccount` do favorecido. Informe `BankAccount.account_type` como `01` (corrente), `02` (pagamento) ou `03` (poupança) e passe `ispb` no pagamento com oito dígitos. Para o Banco do Brasil, informe `ispb="00000000"`. Para `account_digit=" "`, o segmento A grava `0` na posição 42. `pix_txid` é opcional e comporta até 30 posições. Omita `message` nesta modalidade. Com `account_layout="current_089_045"`, A leva os dados bancários do favorecido e B05 mantém inscrição, TXID, ISPB e tipo de conta nas posições do guia; o perfil legado `082/042` continua disponível por padrão. A homologação depende de uma remessa aceita pelo convênio. [Guia Sicredi, seção 5.5 e notas G022–G024](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor) · [Posições e divergência com o ACBr](docs/pagfor-cobertura.md#conta-boleto-pix-e-arrecadação)

Para pagar títulos, passe um lote de até 10.000 objetos `BoletoPayment`. O serviço é `03`, com formas `30` (boleto Sicredi), `31` (outro banco) ou `47` (QR Pix dinâmico). Cada cobrança gera um J e um J52. Informe as partes do título em `payer` e `beneficiary`. No boleto convencional, `sacador_avalista` é opcional. A referência do cliente é opcional e aceita até 20 posições. Use `our_number=""` para deixar o número do banco em branco.

Para QR dinâmico informe a URL extraída do QR em `pix_key`, o vencimento, os valores da guia e `barcode=""` ou 44 zeros. O TXID é opcional. Se enviado, deve conter de 26 a 30 caracteres alfanuméricos. Para um identificador maior, omita o TXID e mantenha a URL. O guia orienta pagar QR estático em outro canal. Na homologação, confirme o movimento nas posições 16–17 do J52. O ACBr grava `01` e as tabelas 5.7 e 5.11 do guia indicam `00`. [Guia PagFor Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

Para pagar contas de concessionárias e tributos com código de barras, passe até 10.000 objetos `ConcessionPayment` no mesmo lote. Cada guia gera um segmento O de inclusão no serviço `22`, forma `11`. Informe o código de arrecadação de 44 dígitos iniciado por `8`, o nome da concessionária ou órgão, o vencimento, a data e o valor do pagamento. Para omitir a referência da empresa, passe `payer_reference=""`. O número do banco deve ficar em branco, como no padrão `our_number=""`.

Por compatibilidade, o modo padrão ainda grava O e N no perfil legado `082/042`. Para a versão atual do Sicredi, chame `SicrediPagForGenerator().generate(remittance, concession_layout="current_089_012")`. Essa opção aceita um lote homogêneo de `ConcessionPayment`, `GpsPayment`, `DarfPayment` ou `DarfSimplesPayment`, gera arquivo `089`, lote `C/22/<11|17|16|18>/012`, indicador de débito `01`, trailer atual e convênio ASCII identificável de até quatro posições em `Company.agreement_code`; ela não pode ser combinada com `historical_taxes=True`. Para O, conta e empresa precisam ser identificáveis e o DV da conta precisa ser numérico. Em O e N, nomes e referências preenchidas não podem começar por espaço ou conter somente zeros; a referência vazia continua válida. A inclusão O ou N pode ser a origem de `generate_cancellation()`; os retornos correspondentes são lidos por `parse_sicredi_concession_return()` e `parse_sicredi_tax_return()`. Ainda é preciso homologar com uma cooperativa e convênio reais. [Guia Sicredi, seções 4.4, 5.2, 5.8, 5.9 e 6](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

Para DARF normal ou Simples com identificação alternativa, use `DarfContributorPayment`; o perfil atual também permite exclusão, com retorno para conferência. [Uso e limites](docs/pagfor-sicredi-darf-contribuinte.md)

Para tributos federais sem código de barras, envie até 10.000 guias do mesmo tipo em `PaymentRemittance.payments`. O serviço `22` gera um registro N por guia. Use `GpsPayment` para GPS (forma `17`), `DarfPayment` para DARF (forma `16`) e `DarfSimplesPayment` para DARF Simples (forma `18`, receita `6106`). Informe `our_number=""` e os valores em `Decimal`. A GPS usa competência `MMAAAA` e exige zero nos campos de outras entidades e atualização monetária, conforme a tabela N1. Para o 13º salário, informe `13AAAA`, por exemplo `132026`. Para gerar o perfil atual, passe `concession_layout="current_089_012"`, ou execute `python examples/generate_pagfor_sicredi.py --gps --leiaute-atual gps_atual.rem`.

Na homologação dos lotes de serviço `22`, confirme as versões de arquivo e lote com a cooperativa. O escritor ACBr e o modo padrão gravam `082/042`; o perfil explícito O/N1/N2/N3 grava `089/012`. As tabelas 5.1 e 5.2 do guia aceitam três dígitos numéricos em cada campo, e a nota da ocorrência HL especifica `089/012` para tributos. [Guia PagFor Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

**Retorno de pagamentos em conta.** Passe os bytes do arquivo a `parse_sicredi_account_return(content)`. O leitor aceita o perfil `089/045`, serviço `20`, nas formas `01` (crédito em conta), `10` (OP à disposição) e `41` (TED). Ele preserva as referências de A, o documento de B e a autenticação e o protocolo de Z. O código `BD` indica agendamento. `02` ou `BF` indicam cancelamento.

Use `production=True` quando a origem do arquivo for produção. A baixa exige inclusão com ocorrência `00`, referências da empresa e do banco, B e Z completos, datas e valores válidos, valor efetivo igual ao agendado e total de lote compatível. Nosso Número, autenticação ou protocolo repetidos no arquivo ficam para conferência, assim como TED por ISPB e lançamentos sem B ou Z. A nota HL embasa a limitação de versão. A validação do perfil em um retorno bancário homologado segue pendente. [Guia PagFor Sicredi, seções 4.3 e 5.1–5.14, notas G012 e G099](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)

Para homologar o DARJ histórico (N8, forma `21`), passe uma tupla de `DarjPayment` em `PaymentRemittance.payments` e chame `SicrediPagForGenerator().generate(remittance, historical_taxes=True)`. Informe a receita com até seis dígitos, CPF ou CNPJ, inscrição estadual de até oito posições, documento de origem de até 16 posições, vencimento e período ou parcela de até seis dígitos. O total soma principal, atualização, mora e multa. O guia público da cooperativa omite a forma `21`. Confirme a aceitação do convênio antes de usar essa opção em produção. [Escritor N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L612-L647)

**IPVA, DPVAT e licenciamento históricos.** Use `IpvaPayment`, `DpvatPayment` ou `LicensingPayment` com `historical_taxes=True`. O arquivo corrige para 240 posições o registro de 239 posições do escritor ACBr. A aceitação exige homologação com a cooperativa. [Uso e limites](docs/pagfor-sicredi-veicular-historico.md)

Para conferir retornos tributários legados `748/082/C/22/042`, use `parse_sicredi_historical_tax_return(conteudo)`. A função lê GPS `17`, DARF `16`, DARF Simples `18`, IPVA `25`, DPVAT `27`, licenciamento `26` e DARJ `21`, preserva o complemento original e expõe os dados da guia; no DARJ, os campos específicos ficam em `payment.darj`. Todos os itens permanecem com `is_settled=False`. Esse leitor usa o perfil de compatibilidade ACBr e retorna `AcbrFederalTaxReturn`; a aceitação e os retornos reais ainda precisam de homologação. O leitor atual `parse_sicredi_tax_return` continua separado e aceita o perfil `089/012`.

Os demais complementos históricos aguardam um leiaute da cooperativa que resolva as seguintes lacunas no escritor Delphi.

| Complemento | Lacuna |
| --- | --- |
| N4 GARE-SP | O detalhe depende de `idTributo`. A enumeração do ACBr omite os tipos GARE `22/23/24`. [Conversão do indicador](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L963-L969) |
| N9 FGTS | O escritor preenche as 120 posições do complemento com espaços. Faltam os dados que identificam o recolhimento. [Gravação do N9](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L649-L662) |

```shell
python examples/generate_pagfor_sicredi.py --boleto titulos.rem
python examples/generate_pagfor_sicredi.py --folha folha.rem
python examples/generate_pagfor_sicredi.py --pix qr.rem
python examples/generate_pagfor_sicredi.py --concessionaria contas.rem
python examples/generate_pagfor_sicredi.py --darj-historico darj.rem
```

## PagFor Banrisul

**Retorno de boleto com Pix.** Quando o retorno contém dois complementos J52, `pix_j52` interpreta o segundo como Pix, seguindo a ordem indicada na tabela do manual. Os dados brutos dos complementos ficam disponíveis e o pagamento permanece para conferência. [Detalhes e limites](docs/pagfor-banrisul-retorno-pix.md)

**Alteração de data.** Para reagendar crédito interno, use `BanrisulTransferReschedule` e `generate_transfer_rescheduling`. A identificação do agendamento e o total do trailer precisam ser homologados com o banco. [Uso e limites](docs/pagfor-banrisul-alteracao-credito.md)

`BanrisulTedCitPayment` informa o identificador CIT de uma TED, inclusive na exclusão. A interpretação e o retorno exigem homologação. [Uso e limites](docs/pagfor-banrisul-ted-cit.md)

**Cancelar guias federais.** `generate_tax_cancellation(remessa, original_agreement_code=..., last_file_sequence=...)` exclui GPS, DARF ou DARF Simples em lotes separados, preservando os dados da guia e gravando movimento `999`. Para multilote, use `operations=("cancel_tax", ...)`. O gerador verifica convênio, NSA e guias repetidas; a chave usada pelo banco para localizar a exclusão e a totalização ainda precisam de confirmação na homologação. [Manual BanriPag, segmento N](https://www.banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240_versao_14_06_24.pdf?cache=19#page=24)

**Folha salarial.** Use `BanrisulPayrollPayment(payment, purpose)` com `BanrisulPagForGenerator().generate_payroll(remessa)`. A finalidade salarial é opcional e pode ser `01`, `03`, `08`, `12` ou `13`. Para incluir folha em arquivo multilote, use `operations=("payroll", ...)`. `parse_banrisul_payroll_return` e o leitor misto preservam os dados para conferência, sem baixa automática. Confirme os requisitos do convênio e homologue remessa e retorno. [Manual BanriPag](https://www.banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=15)

Para solicitar exclusão de folha, use `generate_payroll_cancellation(remessa, original_agreement_code=..., last_file_sequence=...)` ou `operations=("cancel_payroll", ...)` no multilote. A remessa preserva os dados e valores dos empregados e grava `999` no segmento A. A aplicação específica à folha e a chave usada pelo banco dependem de homologação.

**Retorno com vários lotes.** Use `parse_banrisul_return(conteudo, production=True, payment_file=True)` para ler conta, boletos, arrecadação e tributos na ordem do arquivo. Os dois indicadores só devem ser ativados após confirmar a origem e o tipo do retorno. `batch_types` identifica a modalidade de cada lote; comprovantes repetidos entre modalidades bloqueiam a baixa dos itens envolvidos. Nosso Número é comparado dentro de cada modalidade; a integração deve verificar colisões entre modalidades se usá-lo como chave global. Pix, OP, conta de pagamento e tributos permanecem para conferência, e a captura DDA usa o leitor próprio. Homologue os retornos com o banco.

**Arquivo com vários lotes.** Use `BanrisulPagForGenerator().generate_batches((remessa_a, remessa_b))` para reunir lotes compatíveis da mesma empresa, convênio, sequência, data/hora e ambiente. Para combinar inclusões e exclusões, informe uma tupla `operations` por lote, usando `"include"`, `"cancel_concession"`, `"cancel_transfer"`, `"cancel_boleto"` ou `"cancel_tax"`; cancelamentos também exigem `original_agreement_code` e `last_file_sequence`. Para DARJ, inclusão e exclusão estrutural exigem `darj_profile="acbr_compatibility"` e homologação. O limite é de 9.998 lotes e 999.999 registros físicos; qualquer erro impede a geração parcial. Homologue as combinações com o Banrisul. [Manual BanriPag](https://banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240_versao_14_06_24.pdf?cache=0#page=4)

**Captura DDA.** Use `parse_banrisul_dda_return(conteudo_em_bytes)` para ler arquivos do banco `041` a partir da versão `084`, com lotes de informação `I/03` a partir da versão `022`. Cada título de `resultado.batches[i].titles` reúne G, H e Y-03, incluindo cedente, condições de cobrança e sacado. O movimento `02` informa baixa pelo cedente e serve apenas para conferência. O J53 identifica um vínculo em remessas de boletos. Homologue o convênio DDA com um retorno real anonimizado antes de usar a captura em produção. [Leiaute DDA do Banrisul](https://banrisul.com.br/bob/site/link/midias/46938_DDA_Sacado_Eletronico_leiaute_padrao_FEBRABAN_vrs28122009.pdf#page=4)

**Retorno de boletos.** Use `parse_banrisul_boleto_return(conteudo, production=True, payment_file=True)` para o arquivo de pagamentos efetuados do BanriPag. O leitor aceita boletos Banrisul e de outros bancos (formas 30 e 31), inclusive quando o pagador do boleto difere do titular do convênio. Para a baixa, confere as partes do J52, o código de barras, o valor integral e o comprovante Z. Na forma `47`, aceita exatamente o J e um J52 Pix, preserva o complemento em bruto e expõe `pix_j52` com pagador, beneficiário, chave ou URL (`pix_key`) e TXID; nunca marca `is_settled=True`. Boleto híbrido e arquivos de agendamento ficam para conferência. [Manual BanriPag, J/J52](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=20) · [Regras da baixa](docs/pagfor-cobertura.md#retorno-de-boletos-no-banrisul)

Para a baixa automática, o cabeçalho deve identificar o banco como `BANRISUL` e ter densidade `01600` ou `06250`. Campos reservados divergentes no arquivo ou lote exigem conferência. Se dois pagamentos repetirem o mesmo índice de rastreabilidade e as duas partes da autenticação Z, ambos ficam para conciliação, mesmo quando os Nossos Números são diferentes. [BanriPag, campos de controle do arquivo](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=9) · [Composição de Z](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=27)

**Ler retornos de pagamentos em conta.** Use `parse_banrisul_account_return` para ler os lotes de fornecedores C/20 do arquivo 107, lote 107. O banco disponibiliza arquivos distintos para consistência/agendamento, pagamentos não realizados, pagamentos efetuados e devoluções. Informe `payment_file=True` somente para o terceiro e `production=True` quando a origem confirmar produção. Com os valores padrão, o leitor preserva os pagamentos para conferência. [BanriPag, arquivos de retorno](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=8)

Para fornecedores convencionais, o leitor aceita C de retenções repetidos. `replacement_account` mantém os dados do primeiro C; `retentions` e `raw_c_complements` preservam todos, sem baixa automática. `credited_payment_account` expõe a posição 128–147 do formato genérico; confirme seu significado com o banco e homologue o retorno. [Testes](tests/test_pagfor_banrisul_retention_return.py)

```python
from pathlib import Path
from pagfor import parse_banrisul_account_return

retorno = parse_banrisul_account_return(Path("pagamentos.ret").read_bytes(), production=True, payment_file=True)
for lote in retorno.batches:
    for pagamento in lote.payments:
        if pagamento.is_settled:
            print(pagamento.payer_reference, pagamento.our_number, pagamento.effective_amount)
```

O leitor verifica a baixa de crédito em conta corrente Banrisul (01) pela ocorrência 00, referências, conta de destino, datas, valor integral e total do lote. Se houver Z, confere a autenticação com o Nosso Número, a data efetiva e o valor. Conta substituída em C, TED (03/41/43), poupança (05), OP (10) e Pix (45) seguem para conciliação manual. A homologação com retornos reais do convênio está pendente. [Segmentos A/B](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=13) · [Autenticação BanriPag](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=27)

**Retorno de tributos federais.** Use `parse_banrisul_tax_return(conteudo)` para ler GPS, DARF e DARF Simples nos lotes `C/22/17`, `C/22/16` e `C/22/18`, todos na versão `012` do arquivo BanriPag `107`. Cada N expõe referências, contribuinte, data, valor, ocorrências e a guia N1/N2/N3; W repetível e Z opcional permanecem associados ao pagamento. Esta API é somente de conferência: `is_settled` é sempre `False`, inclusive com ocorrência `00`, e ela não recebe opção de produção ou baixa. Homologue exemplos reais do convênio antes de usar os dados em conciliação. [Manual BanriPag, N/N1--N3](https://banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=25)

**Retorno de arrecadação.** Use `parse_banrisul_concession_return(conteudo)` para ler contas e tributos com código de barras no lote `C/22/11/107`. O resultado expõe O, os complementos W repetíveis em bruto e a autenticação Z opcional; `is_settled` é sempre `False`, inclusive com ocorrência `00`. O manual BanriPag não descreve a semântica de W nesse retorno, portanto use-o somente para conferência. [Manual BanriPag, O/Z e trailer](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=22)

`BanrisulPagForGenerator().generate(remittance)` gera um lote de fornecedores, arrecadação ou tributos para o banco `041`. O arquivo usa a versão `107`; os lotes usuais e o perfil DARJ usam `107`, enquanto N1/N2/N3 usam `012`. Cada `AccountPayment` gera um segmento A com a referência de até 20 caracteres ASCII e um B com o CPF ou CNPJ do favorecido. Informe o convênio numérico de até seis dígitos e use `"0"` para o DV da agência da empresa. O gerador completa o convênio com zeros à esquerda.

| Modalidade | Forma do lote | Câmara | Finalidade |
| --- | --- | --- | --- |
| Crédito em conta Banrisul | `01` | `000` | Omita `transfer_method` e `transfer_code`. |
| Ordem de Pagamento à disposição | `10` | `000` | Use `BanrisulOrderPayment` em lote exclusivo. |
| TED para outro banco | `03` | `018` | Use `transfer_method="TED"` e cinco dígitos em `transfer_code`. |
| DOC histórico | `03` | `700` | Use `transfer_method="DOC"`, finalidade de dois dígitos e valor inferior a R$ 5.000,00. |
| Pix por chave (B01–B04) | `45` | `009` ou `888` | Informe a chave em `PixTransferPayment.pix_key`. Um `ispb` válido de oito dígitos seleciona a câmara `888`. |
| Pix por dados bancários (B05) | `45` | `009` | Use `PixTransferPayment` com `pix_key=None`, `Beneficiary` com conta COMPE e `ispb` omitido. |
| Boleto em reais | `30` ou `31` | — | Use `BoletoPayment` com barcode de 44 dígitos. |
| Pix por QR Code | `47` | — | Use `BoletoPayment` com `pix_key` e barcode vazio, em espaços ou zerado. |
| GPS sem código de barras | `17` | — | Use `GpsPayment` em lote exclusivo `C/22/17/012`. |
| DARF normal sem código de barras | `16` | — | Use `DarfPayment` em lote exclusivo `C/22/16/012`. |
| DARF Simples sem código de barras | `18` | — | Use `DarfSimplesPayment` em lote exclusivo `C/22/18/012`. |
| DARJ | `21` | — | Use `DarjPayment` em lote exclusivo com `darj_profile="acbr_compatibility"`, em `C/22/21/107`. |

Use uma forma de lote por arquivo e `test_mode=False`. O DOC existe para reproduzir arquivos históricos. A homologação com o Banrisul está pendente. [Manual BanriPag CNAB 240](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf)

**Ordem de Pagamento à disposição.** Use um lote exclusivo de `BanrisulOrderPayment` com `IdentifiedParty`, agência Banrisul de saque (até quatro dígitos), `PostalAddress`, vencimento, valor nominal, data/valor de pagamento e referência. A OP não usa `BankAccount` do favorecido: o gerador fixa o banco `041`, grava agência `0AAAA` e zera conta e DVs no A; o B obrigatório leva CPF/CNPJ, endereço, CEP, UF, vencimento e valor nominal. A data do pagamento deve ser igual ou posterior à geração. A alteração de data e a exclusão estão disponíveis via `BanrisulOrderScheduleInstruction`; sua identificação exige homologação. A baixa automática permanece fora desta rota e a ocorrência posterior de saque depende de configuração do convênio. [Uso e limitações](docs/pagfor-banrisul-manutencao-op.md) Gere um arquivo fictício com `python examples/generate_pagfor_banrisul.py --op op.rem` e homologue a modalidade antes de produção. [Segmentos A/B BanriPag](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=11)

**Pix por chave (B01–B04).** Use `PixTransferPayment` com `IdentifiedParty`, data de pagamento igual ou posterior à geração, valor, referência e chave (telefone internacional, e-mail, CPF/CNPJ numérico ou aleatória). A chave determina o destino. O segmento A zera banco, agência e número da conta, inclusive quando o favorecido contém dados bancários. O CPF/CNPJ informado como chave deve coincidir com a inscrição do favorecido. Você pode informar um `pix_txid` de até 35 posições. Deixe `message=""`. Para um destino que exige identificação por ISPB, informe `ispb` para gravá-lo em B. [Manual BanriPag, segmentos A e B Pix](https://banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf#page=13)

Para telefone, e-mail e chave aleatória, a inscrição do favorecido é opcional. Passe `IdentifiedParty(nome, "")` para zerar as posições 18–32 do segmento B. O banco confere o CPF/CNPJ quando preenchido. Para telefone, use o formato internacional E.164, por exemplo `+14155552671`. [Formato das chaves no DICT](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/API-DICT.html)

**Pix por dados bancários (B05).** Use `PixTransferPayment` com `pix_key=None` e um `Beneficiary` com nome, CPF ou CNPJ numérico diferente de zero e `BankAccount`. Informe o COMPE de três dígitos, a agência e a conta com números diferentes de zero, além dos respectivos DVs. Para o banco `041`, a agência tem até quatro dígitos significativos e a conta tem até nove. Com o preenchimento à esquerda, A.24–28 começa por `0` e A.30–41 começa por `000`. O DV da agência pode ficar em branco e o DV combinado aceita `None`, espaço ou `"0"`. Informe `account_type="01"` para conta corrente, `"02"` para conta de pagamento ou `"03"` para poupança. Use uma data de pagamento igual ou posterior à geração. Deixe `message=""`. O `pix_txid` é opcional e admite até 35 posições.

Sem `payment_account_number`, o B05 gera A/B em `C/20/45/107`. Sem `ispb`, usa câmara `009` e deixa B.233–240 em branco. Com `ispb` de exatamente oito dígitos não zero, usa câmara `888`, preserva o COMPE informado em A.21–23 e grava o ISPB em B.233–240; não substitua o COMPE por `000` sem orientação contratual do Banrisul. O B grava a inscrição em 18–32, o TXID em 33–67 e o tipo de conta em 68–69. Pix por dados bancários e Pix por chave podem compartilhar o mesmo lote. A homologação do convênio está pendente e o retorno Pix segue para conciliação manual. [Layout BanriPag, B05](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=19) · [Cobertura do Pix Banrisul](docs/pagfor-cobertura.md#transferência-pix-no-banrisul)

**TED e Pix para instituição de pagamento.** Para usar o serviço `23`, informe no `BankAccount` do favorecido `account_type="02"` e `payment_account_number` com os 20 dígitos da conta de pagamento, além da agência e da conta corrente da instituição. O gerador aceita até dez dígitos para essa conta corrente e não trunca números. TED usa forma `03`; Pix por dados bancários usa forma `45` e `pix_key=None`. Cada pagamento gera A/B/C, com agência e conta corrente em C.093–111 e a conta de pagamento em C.128–147. Não misture serviço 23 com pagamentos comuns no mesmo lote. Para câmara `888`, informe ISPB de oito dígitos; se não houver COMPE, use banco `000`. O campo `ispb` em `AccountPayment` fora desse perfil é rejeitado, para evitar perda silenciosa. A exclusão usa `generate_transfer_cancellation` com os dados originais, convênio e NSA anterior. O retorno C/23 é lido por `parse_banrisul_account_return`, expõe o serviço e, quando C estiver presente, a conta em `replacement_account.payment_account`; permanece para conferência, sem baixa automática. A edição BanriPag de 2025 e outra edição pública divergem sobre A.021–023 para as câmaras 018/888: confirme o preenchimento com o convênio antes de produção. Exemplo fictício: `python examples/generate_pagfor_banrisul.py --pix-conta-pagamento pix-instituicao.rem`. [Manual BanriPag, segmento C](https://banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=19)

Para pagar boletos, passe um lote de `BoletoPayment` com código de barras de 44 dígitos em reais, pagador e beneficiário. O serviço é `20`. O prefixo `041` seleciona a forma `30` e os demais bancos usam a forma `31`. Separe as duas formas em arquivos distintos. Cada boleto gera um J e um J52 convencional com movimento `01`. O gerador completa `payer_reference` e `our_number` com zeros à esquerda até 20 posições, preservando letras e dígitos. Informe `our_number=""` para enviar o campo zerado.

No Banrisul, o campo opcional `sacador_avalista` aceita um `IdentifiedParty` com nome e CPF ou CNPJ do emissor original nos boletos convencionais. O J52 grava esses dados nas posições 132–187. Quando o campo é omitido, o documento fica zerado e o nome fica em branco.

Para uma cobrança Pix por QR Code, use um lote exclusivo de `BoletoPayment` na forma `C/20/47/107`. Informe em `pix_key` uma chave estática ou URL dinâmica com domínio e caminho; ela ocupa o J52 `[131:210]`. A chave estática exige `pix_txid`; na URL dinâmica ele é opcional e, quando informado, ocupa `[210:240]`. O QR aceita somente `barcode=""`, 44 espaços ou 44 zeros. O pagador, vencimento, valor nominal e valor de pagamento continuam obrigatórios; `beneficiary_name=""` e `beneficiary=IdentifiedParty("", "")` são aceitos. Não informe `sacador_avalista`. Cada pagamento produz somente J e J52 Pix, com movimento `01` no J52 — não há J52 convencional nem fluxo híbrido nesta modalidade. A homologação do convênio BanriPag continua obrigatória antes de produção. [Leiaute BanriPag, páginas 19–21](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=19)

Para incluir contas ou tributos com código de barras de arrecadação, passe um lote de `ConcessionPayment`. Informe o código de 44 dígitos iniciado por `8`, o nome da concessionária ou órgão público, as datas de vencimento e pagamento, o valor e a referência da empresa (`payer_reference`). Cada pagamento gera um segmento O com serviço `22` e forma `11`. As referências são alfanuméricas e o campo opcional `our_number` fica em branco quando omitido. Execute `python examples/generate_pagfor_banrisul.py --concessionaria arrecadacao.rem` com `PYTHONPATH=src` para gerar um exemplo. [Manual BanriPag, seções 4.1.1 e 4.1.1.8](https://pt.scribd.com/document/806738088/Banrisul-Contas-a-Pagar-Brr-Layout-Febraban-Cnab-240-Versao-14-06-24)

**Cancelar arrecadação agendada.** Reenvie somente os `ConcessionPayment` originais em uma nova `PaymentRemittance` e chame `BanrisulPagForGenerator().generate_concession_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)`. A sequência da nova remessa precisa ser exatamente o NSA posterior ao último arquivo enviado. Preserve código de barras, concessionária, vencimento, data de pagamento, valor, Seu Número e, quando devolvido pelo banco, o Nosso Número. O gerador emite `O999` (movimento `9` e instrução `99`), recompõe sequências e trailers e mantém no total do lote a soma dos valores das contas selecionadas. W, FGTS, alteração e baixa automática não pertencem a esse fluxo; confirme a exclusão no retorno e homologue o convênio antes de produção. [Manual BanriPag, segmento O e G060/G061](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=0#page=24)

**Cancelar crédito ou Pix agendado.** Reenvie exclusivamente os `AccountPayment` ou exclusivamente os `PixTransferPayment` da inclusão original e chame `BanrisulPagForGenerator().generate_transfer_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)`. A sequência deve ser o NSA imediatamente posterior ao último arquivo enviado. O gerador reconstitui a remessa original gerada por esta biblioteca, emite `A999` e o respectivo B, recompõe sequências e trailers e conserva o total dos pagamentos selecionados. Não aceite um identificador isolado, arquivo de retorno, boleto ou arrecadação como origem; crédito interno, TED, DOC e Pix devem ficar em lotes separados. A exclusão somente é aplicável a pagamento futuro ou ainda não liquidado no dia. Confirme o retorno e homologue o convênio antes de produção. [Manual BanriPag, A/B e G060/G061](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=11)

**Cancelar boleto agendado.** Reenvie os `BoletoPayment` originais em um lote exclusivo e use `BanrisulPagForGenerator().generate_boleto_cancellation(remittance, original_agreement_code=convenio_original, last_file_sequence=ultimo_nsa)`. O método exige convênio correspondente, NSA sucessor, referência identificável e código de barras em reais com banco e dígito verificador válidos; não aceita códigos ou referências repetidos nem mistura de formas 30 e 31, Pix ou vínculo DDA. Gera J `999` e J52 `01`, preserva os demais dados e soma os pagamentos no trailer. A chave usada pelo banco para localizar a inclusão e o tratamento do total na exclusão devem ser confirmados na homologação. Confira a resposta do banco; o envio do arquivo não comprova o cancelamento. Exemplo fictício: `python examples/generate_pagfor_banrisul.py --cancelar-boleto exclusao-boleto.rem`. [Manual BanriPag, J e J52](https://banrisul.com.br/BOB/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=0#page=20)

**Tributos federais sem código de barras.** Use uma tupla exclusiva de `GpsPayment`, `DarfPayment` ou `DarfSimplesPayment`. Cada guia gera uma única linha N de 240 posições: GPS usa N1/forma `17`, DARF normal N2/forma `16` e DARF Simples N3/forma `18`. O arquivo continua `107`, mas o lote é `C/22/<forma>/012`. A receita tem quatro dígitos e dois espaços; `6106` é reservada ao DARF Simples. GPS aceita os tipos CNAB de contribuinte, incluindo CNPJ, CPF, NIT/PIS/PASEP, CEI, NB, título, DEBCAD e referência. No DARF Simples, `due_date` deve ficar `None`, pois N3 não possui essa posição. A exclusão estrutural está disponível e requer homologação; o retorno está disponível somente para conferência e não faz baixa automática. Homologue o convênio e a modalidade antes de produção. [Manual BanriPag, N1–N3](https://banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=25) · [regra de versão do ACBr](https://www.projetoacbr.com.br/forum/topic/76046-pagfor-subir-novos-fontes/)

**DARJ N8 de compatibilidade ACBr.** Use um lote exclusivo de `DarjPayment` e `BanrisulPagForGenerator().generate(remittance, darj_profile="acbr_compatibility")`. O arquivo `041/107` usa lote `C/22/21/107` e o segmento N8 herdado da base ACBr. A fonte Banrisul define a versão de lote `107`; serviço `22` e forma `21` são escolhas deste perfil, sem confirmação no manual ou de aceite pelo banco. O retorno N8 é lido para conferência, sem baixa automática. A exclusão estrutural `999` usa o perfil explícito e depende de confirmação da chave e homologação. [Uso e limites](docs/pagfor-banrisul-darj-exclusao-acbr.md) Homologue o convênio antes de produção. [Escritor Banrisul](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas) · [Escritor N8 da base](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas)

Com `PYTHONPATH=src`, execute `python examples/generate_pagfor_banrisul.py` para gravar a remessa de crédito em conta, `python examples/generate_pagfor_banrisul.py --op op.rem` para uma OP à disposição, `python examples/generate_pagfor_banrisul.py --pix-ispb pix-ispb.rem` para um Pix B05 por ISPB, `python examples/generate_pagfor_banrisul.py --boleto boleto.rem` para um boleto convencional, `python examples/generate_pagfor_banrisul.py --pix-qr pix.rem` para uma cobrança Pix por QR Code, `python examples/generate_pagfor_banrisul.py --cancelar-concessionaria exclusao.rem` para a exclusão fictícia de uma conta agendada, `python examples/generate_pagfor_banrisul.py --cancelar-transferencia exclusao-transferencia.rem` para a exclusão fictícia de um crédito em conta, ou `--gps`, `--darf` e `--darf-simples` para as respectivas guias fictícias.

Para uma DARJ fictícia, execute `python examples/generate_pagfor_banrisul.py --darj-acbr darj.rem`.

### Tributos de compatibilidade ACBr

Para gerar guia sem código de barras, passe um lote homogêneo e ative o perfil explícito:

```python
resultado = gerador.generate(remessa, tax_profile="acbr_compatibility")
```

Use `GpsPayment` para N1/forma `17`, `DarfPayment` para N2/forma `16`, `DarfSimplesPayment` para N3/forma `18`, `IpvaPayment` para N5/forma `25`, `DpvatPayment` para N6/forma `27` e `LicensingPayment` para N7/forma `26`. O serviço é `22`; N3 fixa a receita `6106` e exige `due_date=None`. Para veículos, informe receita, contribuinte, exercício, RENAVAM, UF, município, placa (`LLLNNNN` ou Mercosul `LLLNLNN`) e novo RENAVAM; IPVA aceita opção `1` a `8`, DPVAT grava a opção `5` e licenciamento grava `5` e retirada do CRLV `1` ou `2`. Cada guia gera um N de 240 posições, o limite é 99.999 guias e DDA, Pix e opções de arrecadação não podem ser combinados ao perfil.

Os adaptadores listados também aceitam `GareSpPayment` para N4 nas formas `22` (ICMS), `23` (DR) e `24` (ITCMD), com um tipo por lote. O retorno expõe os campos em `payment.gare_sp` para conferência e não faz baixa automática. O indicador 22/23/24 foi incluído no Python porque a enumeração do ACBr não o contempla; a remessa e o retorno dependem de homologação no convênio.

| Banco | Arquivo/lote N1–N7 |
| --- | --- |
| CECRED/Ailos | `088/C/22/<forma>/045` |
| Cresol | `087/C/22/<forma>/012` |
| Safra | `103/C/22/<forma>/000` |
| Unicred Cooperativa | `103/C/22/<forma>/042` |
| HSBC legado | `020/C/22/<forma>/020` |
| Inter legado | `103/C/22/<forma>/000` |
| Sicoob | `087/C/22/<forma>/012` |
| Banrisul | `107/C/22/<forma>/107` para N4–N7; N1–N3 usam `012` |

No Sicoob e Banrisul, N1–N3 preservam os validadores e o leiaute próprios mesmo no multilote com o perfil. Para ler N4–N7 desses bancos, use `parse_sicoob_acbr_tax_return` ou `parse_banrisul_acbr_tax_return`; os leitores mistos `parse_sicoob_return` e `parse_banrisul_return` também aceitam essas guias e identificam seus lotes como `tax_acbr`. No Inter, use `parse_inter_tax_return`. N4–N7 ficam para conferência, sem baixa automática. Nos leitores mistos, comprovantes duplicados impedem a baixa dos demais lotes envolvidos; o Sicoob também verifica referências duplicadas entre guias nativas e ACBr. N5–N7 usam a estrutura de 240 posições do Python, pois o escritor base ACBr examinado gera 239; homologue cada modalidade antes de produção.

Os exemplos aceitam `--tributo gps`, `--tributo darf` ou `--tributo darf-simples`:

```shell
python examples/generate_pagfor_cecred.py --tributo darf-simples cecred_das.rem
python examples/generate_pagfor_cresol.py --tributo darf cresol_darf.rem
python examples/generate_pagfor_safra.py --tributo gps safra_gps.rem
python examples/generate_pagfor_unicred_cooperativa.py --tributo darf-simples unicred_das.rem
python examples/generate_pagfor_hsbc.py --tributo darf hsbc_darf.rem
python examples/generate_pagfor_inter.py --tributo gps inter_gps.rem
```

N1/N2/N3 reproduzem a estrutura herdada pelo ACBr. Para N5/N6/N7, o escritor Delphi genérico tem 239 posições; este projeto usa um serializador CNAB de 240 posições, baseado no padrão FEBRABAN, sem afirmar que qualquer banco aceite a variante. O retorno N5/N6/N7 dos cinco perfis legados é estruturado somente para conferência; manutenção e baixa automática permanecem fora desta rota. Consulte a [matriz de cobertura](docs/pagfor-cobertura.md#guias-tributárias-e-complemento-w) antes de produção.

#### Retorno tributário de compatibilidade ACBr

Para conferência de retorno, use `parse_cecred_tax_return`, `parse_cresol_tax_return`, `parse_hsbc_tax_return`, `parse_safra_tax_return`, `parse_unicred_tax_return` ou `parse_inter_tax_return`. Elas aceitam, respectivamente, apenas `085/088/045`, `133/087/012`, `269/020/020`, `422/103/000`, `136/103/042` e `077/103/000`, com lote `C/22`. Os cinco primeiros perfis aceitam as formas `17`, `16`, `18`, `25`, `27` e `26`; no retorno, `guide.vehicle` expõe exercício, RENAVAM, UF, município, placa, opção de pagamento, retirada de CRLV quando houver e novo RENAVAM de N5/N6/N7. O Inter permanece limitado às formas `17`, `16` e `18` tanto na remessa quanto no retorno. O leitor valida envelope, sequenciais e contagens, preserva B/W/Z físicos brutos e aceita Ctrl-Z terminal. Todos os pagamentos ficam com `is_settled=False`: não há parâmetro de produção, baixa, manutenção ou homologação. A aceitação das guias Inter depende de homologação do convênio.

#### Retorno de boletos de compatibilidade ACBr

Para conferir boletos convencionais, use `parse_cecred_boleto_return`, `parse_cresol_boleto_return`, `parse_hsbc_boleto_return`, `parse_safra_boleto_return` ou `parse_unicred_boleto_return`. Elas aceitam somente retorno tipo `2`, lote `C/20`, formas `30` e `31`, e os perfis `085/088/045`, `133/087/000` (forma 30) ou `040` (forma 31), `269/020/020`, `422/103/000` e `136/103/042`. O leitor normaliza J, J52, J53 e Z, preserva J99/B/C/D/5 em bruto, valida envelope, sequenciais e contagens, e aceita um Ctrl-Z terminal. Mesmo com ocorrência `00` ou comprovante Z, `is_settled=False`: não há Pix 47, baixa, manutenção, parâmetro de produção ou homologação nessa rota.

#### Retorno de arrecadação de compatibilidade ACBr

Para conferir arrecadação, use `parse_cecred_concession_return`, `parse_cresol_concession_return`, `parse_hsbc_concession_return`, `parse_safra_concession_return` ou `parse_unicred_concession_return`. Elas aceitam somente retorno tipo `2` e, respectivamente, os lotes `C/22/11`, `C/22/11`, `C/20/13`, `C/22/11` e `C/20/11`, com os perfis `085/088/045`, `133/087/012`, `269/020/020`, `422/103/000` e `136/103/042`. O leitor abre cada grupo em O, preserva W/5/Z físicos em ordem e normaliza as autenticações Z; no HSBC, o indicador `N` após o Nosso Número fica preservado na reserva bruta. Envelope, sequenciais e contagens são validados, inclusive Ctrl-Z terminal. Todo lançamento mantém `is_settled=False`: não há Pix, baixa, manutenção, parâmetro de produção ou homologação nesta rota.

#### Retorno de conta de compatibilidade ACBr

Para conferir pagamentos em conta, use `parse_cecred_account_return`, `parse_cresol_account_return` ou `parse_safra_account_return`. Elas aceitam somente retorno tipo `2` nos perfis `085/088/C/20/<01|03|41|45>/045`, `133/087/C/20/<01|03|41>/045` e `422/103/C/20/<01|03>/000`. Cada grupo abre em A e preserva B/C/D/5/Z na ordem física, inclusive repetições; A, B convencional, C e Z recebem leitura posicional, enquanto B Pix, D e 5 permanecem brutos. No CECRED, a forma `45` é lida apenas estruturalmente: não interpreta a chave Pix nem habilita remessa Pix. Envelope, sequenciais e contagens são validados, inclusive Ctrl-Z terminal. Todos os lançamentos mantêm `is_settled=False`: não há parâmetro de produção, baixa, manutenção ou homologação nessa rota. O HSBC oferece `parse_hsbc_account_return` em perfil estrutural explícito; seu escritor diverge dos offsets-base, portanto os registros brutos devem ser conferidos. Unicred usa leitor próprio para A/B e não lê Z. [Limites HSBC](docs/pagfor-hsbc-retorno-conta-acbr.md)

#### Extrato e conciliação CNAB-240 (Segmento E)

`parse_acbr_statement_return(content, profile=...)` lê lotes `E/04` na forma
`40`, somente para conferência. O retorno expõe saldos inicial e
final, bloqueios, limite, totais, conta textual e lançamentos E; o documento
E.202–240 é preservado integralmente, inclusive pontuação nas últimas dez
posições. Estrutura física, identidade da conta, sequenciais, totais, trailer
de lote e trailer de arquivo são validados. A área H5.213–240 fica bruta,
pois é reservada pelo leiaute de extrato. Não há baixa, matching, envio ou
`is_settled`.

```python
from pagfor import AcbrStatementProfile, parse_acbr_statement_return

profile = AcbrStatementProfile(
    bank_code="085",
    bank_name="Perfil de extrato do convênio",
    file_versions=("088",),
    batch_versions=("045",),
)
statement = parse_acbr_statement_return(open("extrato.ret", "rb").read(), profile=profile)
```

Não há perfil bancário pronto nesta API: as versões encontradas nos escritores
de remessa ACBr não comprovam que o banco emita retorno E. Para produção,
configure o perfil somente com manual aplicável ou arquivo real anonimizado e
homologue o fluxo.

## PagFor CECRED (Ailos)

**Pix por arquivo.** O perfil `pix_profile="ailos_103"` gera transferências por chave ou dados bancários; `parse_cecred_pix_return()` lê o retorno para conferência. O leiaute consultado possui divergências que precisam ser confirmadas na homologação da cooperativa. [Uso e limites](docs/pagfor-cecred-pix.md)

**Vários lotes e retorno misto.** `generate_batches` reúne lotes com opções individuais; `parse_cecred_return` lê os retornos `088` de conta, boleto, arrecadação e tributos para conferência. O perfil Pix `046` usa arquivo e leitor separados. A combinação de modalidades precisa de homologação. [Remessa](docs/pagfor-cecred-multilote.md) · [Retorno](docs/pagfor-cecred-retorno-misto.md)

**B com dados adicionais.** Use `CecredSupplierSegmentBPayment` para informar os campos 10/11/12; ele também pode ser combinado com retenções no segmento C. Para retorno com a mesma estrutura, use `parse_cecred_account_return(conteudo, b_layout="acbr_information")`; a leitura é para conferência e precisa de homologação da cooperativa. [Uso e limites](docs/pagfor-cecred-segmento-b.md)

`CecredPagForGenerator().generate(remittance)` gera um lote de fornecedores (serviço `20`) para o banco `085`, com segmentos A/B por `AccountPayment` ou J/J52 por `BoletoPayment`. O adaptador segue o arquivo `088` e o lote `045` do ACBr. Informe o convênio da cooperativa em `Company.agreement_code`, com até 20 caracteres ASCII. A referência de cada pagamento também aceita até 20 posições. [Escritor CECRED do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancoCECRED.GravarTxtRemessa.pas)

Para solicitar a exclusão de boletos convencionais já agendados, use `CecredPagForGenerator().generate_boleto_cancellation(remessa)` com os dados originais e o `our_number` retornado pela Ailos, obrigatório e único por lote. O arquivo contém J com movimento `999` e J52, conserva os valores e as contagens, e não aceita Pix ou vínculo DDA. Confirme a chave de exclusão e homologue remessa e retorno com a cooperativa. [Manual Ailos v6, cópia](https://pt.scribd.com/document/740052206/Manual-Tecnico-de-Pagamento-por-Arquivo-2021) · [Testes](tests/test_pagfor_cecred_boleto_cancellation.py)

| Modalidade | Forma do lote | Câmara | Dados do pagamento |
| --- | --- | --- | --- |
| Crédito em conta Ailos | `01` | `000` | Omita `transfer_method` e `transfer_code`. |
| TED para outro banco | `41` | `018` | Use `transfer_method="TED"` e finalidade de cinco dígitos em `transfer_code`. |
| DOC histórico | `03` | `700` | Use `transfer_method="DOC"`, finalidade de dois dígitos e valor inferior a R$ 5.000,00. |
| Boleto em reais emitido pelo banco `085` | `30` | — | Informe os 44 dígitos em `barcode`, o pagador e o beneficiário. |
| Boleto em reais emitido por outro banco | `31` | — | O J52 aceita um `sacador_avalista` opcional nas duas formas. |

Use uma modalidade por arquivo e `test_mode=False`. Os títulos são validados pelo formato do código de barras. QR Pix por arquivo depende de confirmação do leiaute com a cooperativa. Neste adaptador, preencher `pix_key` ou `pix_txid` gera um diagnóstico. A homologação bancária segue pendente. O DOC está disponível para reproduzir remessas históricas.

Marque `dda_linked=True` em cada `BoletoPayment` com vínculo DDA e chame `generate(remittance)`. Assim, boletos da mesma forma podem compartilhar o lote e apenas os vinculados recebem J53 após J52. No J53, o pagador final é a empresa titular da conta (`remittance.company`) e o agregador é o pagador original do boleto (`BoletoPayment.payer`). A chamada legada `generate(remittance, dda=True)` continua compatível e acrescenta um J53 a cada boleto. Homologue o lote misto com a Ailos antes de usar em produção. [Orientação da Ailos para pagamentos com vínculo DDA](https://www.ailos.coop.br/releases/mudanca-no-pagamento-por-arquivo)

O limite por lote é de 99.999 detalhes físicos. Cada boleto ocupa duas linhas (J e J52) e cada vínculo acrescenta uma linha (J53). Cabem até 49.999 boletos com até um J53 no lote, ou até 33.333 boletos quando todos têm J53. O total financeiro conta o valor de cada boleto uma vez.

**Arrecadação de compatibilidade ACBr.** Para reproduzir o O simples herdado pelo escritor Delphi, envie somente `ConcessionPayment` e habilite o perfil explicitamente:

```python
CecredPagForGenerator().generate(
    remittance,
    concession_profile="acbr_compatibility",
    concession_service="22",
    concession_form="11",
)
```

O perfil aceita os códigos de serviço e forma enumerados pelo ACBr, gera um O `000` por conta e aceita até 99.999 itens. Mantém arquivo `088`, lote `C/<serviço>/<forma>/045` e P014 em branco; não aceita `concession_debit_indicator`, DDA nem emite W, 5 ou Z. A operação fica em `C`. É paridade posicional com o ACBr, não confirmação de aceite da Ailos: homologue serviço e forma com o convênio antes de produção. [Segmento O base do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932) · [Escritor CECRED](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.BancoCECRED.GravarTxtRemessa.pas)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `CecredPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil herdado do ACBr grava `085/088/C/22/21/045`, com débito em branco e trailers Ailos normais. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`, arrecadação ou DDA; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_cecred.py --darj-acbr darj_cecred.rem` e homologue o convênio antes de produção. [N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

Com `PYTHONPATH=src`, use o exemplo para gerar remessas fictícias.

```bash
python examples/generate_pagfor_cecred.py
python examples/generate_pagfor_cecred.py --boleto boleto.rem
python examples/generate_pagfor_cecred.py --dda dda.rem
python examples/generate_pagfor_cecred.py --dda-misto dda_misto.rem
python examples/generate_pagfor_cecred.py --concessionaria conta.rem
python examples/generate_pagfor_cecred.py --darj-acbr darj_cecred.rem
```

Os comandos geram, na ordem, crédito em conta, boleto convencional, boleto vinculado, dois boletos no mesmo lote com vínculo DDA apenas no primeiro e uma conta de arrecadação de compatibilidade ACBr.

## PagFor Cresol

`CresolPagForGenerator().generate(remittance)` gera um lote de fornecedores para o banco `133`, serviço `20` e arquivo `087`. Para pagamentos em conta, usa um par A/B por `AccountPayment` e a versão de lote `045`. Informe o convênio da cooperativa em `Company.agreement_code`. O convênio e a referência do pagamento em conta aceitam até 20 caracteres ASCII. [Dados da conta de origem](docs/pagfor-cresol-conta-origem.md).

| Modalidade | Forma do lote | Câmara | Dados do pagamento |
| --- | --- | --- | --- |
| Crédito em conta Cresol | `01` | `000` | Omita `transfer_method` e `transfer_code`. |
| TED para fornecedor em outro banco | `41` | `018` | Use `transfer_method="TED"` e finalidade de cinco dígitos em `transfer_code`. |
| DOC histórico | `03` | `700` | Use `transfer_method="DOC"`, finalidade de dois dígitos e valor inferior a R$ 5.000,00. |

Use uma modalidade por arquivo e `test_mode=False`. Em pagamentos em conta, deixe `AccountPayment.ispb` ausente: este perfil não transmite ISPB e rejeita o campo preenchido. O DOC está disponível para reproduzir remessas históricas. A homologação com a Cresol está pendente.

Nos perfis de conta Cresol, Safra e Inter legado, a conta do favorecido aceita `account_type=None` ou `"01"` e rejeita `payment_account_number`: os demais dados de tipo e conta de pagamento não são representados nesses leiautes.

**Segmento B rico de compatibilidade ACBr.** Safra e Cresol também aceitam `AcbrSupplierSegmentBPayment(AccountPayment, segmentos_b)`. A tupla pode ser vazia (emite somente A) ou conter um ou mais `AcbrSupplierSegmentB`; cada B vem após A, recebe sequência física própria e não altera o total financeiro de A. O modelo contém CPF/CNPJ, `PostalAddress`, vencimento, valores de documento/abatimento/desconto/mora/multa, `document_code` e `government_unit_code` de até seis dígitos. Na Cresol, `beneficiary_notice` ocupa B.226 e o ISPB deve ficar ausente; na Safra, B.226 fica em branco, B.227–232 recebe a unidade gestora e B.233–240 recebe `ispb` (em branco para TED/DOC). Um `AccountPayment` sem wrapper continua gerando o B neutro anterior, byte a byte. Esta é compatibilidade posicional com o ACBr, não confirmação de aceite bancário: homologue o convênio antes de produção.

Em Safra, Cresol e Sicredi legado, confira `resultado.warnings`: o aviso `beneficiary_document_not_transmitted` indica que nenhum B contém o CPF/CNPJ informado para o favorecido. Nesse caso, o documento não é transmitido no arquivo, inclusive quando a tupla de segmentos B está vazia. O aviso também é preservado na geração multilote disponível para Safra e Cresol.

Para boletos em reais, forneça um `BoletoPayment` por título, com o código de barras de 44 dígitos, pagador, beneficiário e sacador/avalista opcional. Cada título gera um J e um J52 convencional com movimento de inclusão `00`. O adaptador rejeita campos de QR Pix nesse J52.

| Emissor do boleto | Forma | Versão de lote | Indicador nas posições 223–224 |
| --- | --- | --- | --- |
| Outro banco | `31` | `040` | Espaços |
| Cresol (`133`) | `30` | `000` | `01` |

A forma `30` usa a versão padrão `000` do escritor Cresol no ACBr. Sua aceitação pela cooperativa precisa ser confirmada na homologação. [Escritor Cresol do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Cresol.GravarTxtRemessa.pas)

**Arrecadação de compatibilidade ACBr.** Para reproduzir o O simples herdado pelo escritor Delphi, envie somente `ConcessionPayment` e habilite o perfil explicitamente:

```python
CresolPagForGenerator().generate(
    remittance,
    concession_profile="acbr_compatibility",
    concession_service="22",
    concession_form="11",
    concession_debit_indicator="01",
)
```

O perfil aceita os códigos de serviço e forma enumerados pelo ACBr, gera um O `000` por conta e aceita até 99.999 itens. Na Cresol, as formas `11`, `16`–`19`, `21`–`27` e `91` usam versão `012`; a `31`, `040`; as `01`, `02`, `03`, `10`, `20`, `40`, `41` e `43`, `045`; as demais, `000`. O indicador de débito padrão é `01` e pode ser `01`, `02` ou `03` (a forma `31` o deixa em branco). A operação fica em `C` e o O em `000`; não emite W, 5 ou Z. É paridade posicional com o ACBr, não confirmação de aceite da Cresol: homologue serviço, forma e indicador com o convênio antes de produção. [Conversão de formas no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L777-L808) · [Segmento O no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L970)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `CresolPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil reutiliza o N8 genérico do ACBr em `133/087/C/22/21/012`, com débito `01` e trailers Cresol normais. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`, arrecadação ou DDA; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_cresol.py --darj-acbr darj_cresol.rem` e homologue o convênio antes de produção. [N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

Com `PYTHONPATH=src`, execute `python examples/generate_pagfor_cresol.py` para gravar `pagamentos_cresol.rem`, `python examples/generate_pagfor_cresol.py --boleto boletos_cresol.rem` para boleto de outro banco, `python examples/generate_pagfor_cresol.py --concessionaria conta.rem` para o perfil ACBr ou `python examples/generate_pagfor_cresol.py --darj-acbr darj_cresol.rem` para DARJ estrutural.

## PagFor Unicred Cooperativa

`UnicredCooperativaPagForGenerator().generate(remittance)` gera um lote de fornecedores para o banco `136`, com segmentos A/B por `AccountPayment` ou J/J52 por `BoletoPayment`. O leiaute de arquivo é `103`, e o leiaute de lote é `042`. O número do lote é `0001`, e a agência vem de `BankAccount.branch_number`. [Escritor Unicred do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas)

Informe o convênio em `Company.agreement_code`, com até 20 caracteres ASCII. A referência do pagamento em conta aceita até 16 caracteres ASCII. Deixe o DV combinado da conta da empresa em branco.

| Modalidade | Forma do lote | Câmara | Dados do pagamento |
| --- | --- | --- | --- |
| Crédito em conta Unicred | `01` | `000` | Omita `transfer_method` e `transfer_code`. |
| TED para fornecedor de outra titularidade em outro banco | `41` | `018` | Use `transfer_method="TED"` e informe a finalidade de cinco dígitos. |
| DOC histórico | `03` | `700` | Use `transfer_method="DOC"`, finalidade de dois dígitos e valor inferior a R$ 5.000,00. |

Use uma modalidade por arquivo e `test_mode=False`. A TED com o mesmo CPF ou CNPJ da empresa e do favorecido é rejeitada. O DOC está disponível para reproduzir remessas históricas. A homologação com a Unicred está pendente.

**Retorno em conta.** `parse_unicred_account_return(conteudo)` lê, para conferência, retornos `136/103` de fornecedores `C/20`, lote `042`, nas formas `01`, `03`, `41` e Pix `45`. O A expõe dados previstos e efetivos, incluindo a finalidade TED; o B convencional e C são estruturados. Na forma Pix, B identificado preserva tipo da chave, inscrição, mensagem, UG e ISPB. D/E/F/Z ficam em `raw_complements`, sem interpretar ocorrência ou autenticação, pois a fonte Unicred não chama o leitor de Z. O leitor valida envelopes, sequenciais e contagens e aceita Ctrl-Z terminal; todos os itens ficam com `is_settled=False`. É paridade com a leitura ACBr, não confirmação de contrato de retorno, baixa ou homologação bancária. [Evidências e limites](docs/pagfor-cobertura.md#retorno-em-conta-na-unicred)

**Retorno misto.** `parse_unicred_return(conteudo)` reúne lotes de conta, Pix, boletos, arrecadação e tributos em um único retorno, sem baixa automática. [Uso e limites](docs/pagfor-unicred-retorno-misto.md)

**Remessa com vários lotes.** `UnicredCooperativaPagForGenerator().generate_batches(...)` reúne lotes com opções individuais; a combinação de modalidades precisa de homologação. [Uso e limites](docs/pagfor-unicred-multilote.md)

Para pagar boletos em reais, informe o código de barras de 44 dígitos, o pagador e o beneficiário. O adaptador usa o serviço de fornecedores `20` e escolhe a forma `30` para títulos do banco `136` ou `31` para títulos de outros bancos. Envie cada forma em seu próprio lote. O J aceita as referências opcionais `payer_reference` e `our_number` com até 20 posições. O J52 convencional usa o movimento `01` do ACBr e aceita `sacador_avalista` opcional. Dados de Pix geram diagnóstico, pois o J52 específico da Unicred reserva esses campos à identificação das partes. [Referência de integração PagFor Unicred](https://www.cigam.com.br/wiki/index.php?title=GF_Transmite_Unicred)

**Arrecadação Unimed Lavras (perfil contratual).** Para o convênio específico documentado pela Unimed Lavras, envie somente `ConcessionPayment` e habilite o perfil explicitamente:

```python
UnicredCooperativaPagForGenerator().generate(
    remittance,
    concession_profile="unimed_lavras_2023",
    concession_service="22",  # informe "20" ou "22" conforme o convênio
)
```

O arquivo usa `136/103`; o lote é `C/<20 ou 22>/11/046`, com indicador de débito `01` em 223–224. Cada conta gera somente O de inclusão: código de barras de arrecadação com 44 dígitos iniciado por `8`, concessionária, vencimento, pagamento, valor e Seu Número; `our_number` precisa ficar vazio. O lote comporta até 99.999 contas. Este perfil não atende outras cooperativas ou contratos Unicred, não aceita A/B, J/J52, Pix, FGTS, DDA ou cancelamento, e ainda exige homologação do arquivo pelo convênio. A Nexxera apenas lista O para o banco `136`; a especificação contratual é a fonte do envelope `046/01`. [Tabela de integração Nexxera, página 122](https://documentacao.senior.com.br/gestaoempresarialerp/5.10.4/integracoes/van-bancaria/layoutpadraonexxera-pagamento-pix-clientes-parceiros-erp-v1.7.pdf#page=122) · [Especificação EDI Unimed Lavras, seções 5.1 e 5.3](https://pt.scribd.com/document/694772019/Analise-de-Negocios-Requisito-4654338) · [Segmento O do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L970)

**Arrecadação de compatibilidade ACBr.** Para reproduzir o O simples do escritor Delphi, use um lote exclusivo de `ConcessionPayment` com perfil opt-in:

```python
UnicredCooperativaPagForGenerator().generate(
    remittance,
    concession_profile="acbr_compatibility",
    concession_service="22",
    concession_form="11",
)
```

O perfil gera `136/103/C/<serviço>/<forma>/042`, deixa P014 em branco e emite um O `000` por conta. Aceita os códigos de serviço e forma enumerados pelo ACBr, Nosso Número de até 20 posições e até 99.999 itens. Não emite W, 5 ou Z, não aceita DDA e não substitui o envelope Unimed `046/01`. É paridade posicional com a fonte ACBr, não declaração de aceite da Unicred: homologue serviço, forma e convênio antes de produção. [Cabeçalho Unicred no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L91-L122) · [Segmento O do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L932-L970)

**Pix de compatibilidade ACBr.** Para reproduzir o Pix por chave ou dados bancários que o escritor Delphi da Unicred serializa, envie um lote exclusivo de `PixTransferPayment` e habilite explicitamente o perfil:

```python
UnicredCooperativaPagForGenerator().generate(
    remittance,
    pix_profile="acbr_compatibility",
)
```

O perfil gera `136/103/C/20/45/042`, deixa P014 em branco e produz A+B por pagamento. Aceita telefone, e-mail, CPF/CNPJ, chave aleatória e dados bancários (`01`–`05`). Para `05`, informe `pix_key=None` e um `Beneficiary` com `BankAccount`; em qualquer Pix com conta, deixe `account_type` e `payment_account_number` como `None`, pois não são representados no perfil. No B, TXID tem 30 posições, mensagem 65, chave 99, UG fica em branco e ISPB opcional ocupa oito posições. O adaptador usa a câmara `009` no A como convenção; confirme-a com o convênio. Com `IdentifiedParty`, o A usa destino zerado; com `Beneficiary`, usa banco, agência e conta informados. QR Code e DDA não pertencem a este perfil. O retorno `C/20/45/042` é lido para conferência; baixa automática continua fora do escopo. A implementação é paridade posicional com a fonte ACBr, não confirmação de aceite da Unicred: homologue serviço, forma e convênio antes de produção. [Pix no segmento B Unicred do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.UnicredCooperativa.GravarTxtRemessa.pas#L237-L280) · [Dados de conta](docs/pagfor-unicred-pix-conta.md)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `UnicredCooperativaPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil reproduz o writer genérico do ACBr em `136/103/C/22/21/042`, com indicador de débito em branco e trailers Unicred normais. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`, Pix, arrecadação ou DDA; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_unicred_cooperativa.py --darj-acbr darj_unicred.rem` e homologue o convênio antes de produção. [N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

Com `PYTHONPATH=src`, execute `python examples/generate_pagfor_unicred_cooperativa.py` para gravar `pagamentos_unicred_cooperativa.rem`. Para o exemplo de boleto, execute `python examples/generate_pagfor_unicred_cooperativa.py --boleto boletos.rem`; para o perfil contratual Unimed, execute `python examples/generate_pagfor_unicred_cooperativa.py --concessionaria contas.rem`; para a arrecadação de paridade ACBr, execute `python examples/generate_pagfor_unicred_cooperativa.py --concessionaria-acbr contas-acbr.rem`; para Pix de paridade ACBr, execute `python examples/generate_pagfor_unicred_cooperativa.py --pix-acbr pix-acbr.rem`; para DARJ estrutural, execute `python examples/generate_pagfor_unicred_cooperativa.py --darj-acbr darj_unicred.rem`.

## PagFor Banco Inter

O manual oficial prevê uma nomenclatura específica para o arquivo de remessa; confira a divergência sobre a sequência antes do envio. [Nome do arquivo Inter](docs/pagfor-inter-nome-arquivo.md)

No perfil legado `103/000`, pagamentos em conta rejeitam `AccountPayment.ispb`, pois esse leiaute não transmite o campo. O perfil atual possui tratamento próprio para ISPB.

**Folha de pagamento.** Use `InterPagForGenerator().generate_payroll(remessa)` com `InterPayrollPayment` para crédito em conta Inter. O retorno fica para conferência, sem baixa automática. TED de folha aguarda especificação; homologue a remessa e o retorno com o banco. [Uso e limites](docs/pagfor-inter-folha.md) · [Exemplo](examples/generate_pagfor_inter_payroll.py)

`parse_inter_legacy_return` lê em um único arquivo legado `103/000` lotes de conta, boleto, arrecadação e tributos. O resultado informa `batch_types` e compara os totais em `batch_total_matches`; todos os pagamentos permanecem para conferência, sem baixa automática. A homologação com retorno real está pendente. [Testes](tests/test_pagfor_inter_legacy_mixed_return.py)

Os retornos do perfil legado `103/000` podem ser lidos para conferência com `parse_inter_legacy_account_return` e `parse_inter_legacy_boleto_return`. Eles não efetuam baixa automática; os leitores do perfil atual continuam disponíveis. No segundo J52 Pix do Inter legado e do Safra, as últimas dez posições preservadas em `raw_occurrences` pertencem ao TXID, e `occurrences` fica vazio. Os formatos dependem de homologação com retornos reais. [Testes Inter](tests/test_pagfor_inter_legacy_returns.py)

Em boleto convencional, o J52 preserva o `sacador_avalista` informado. No boleto com Pix, o sacador permanece no J52 convencional e os dados Pix no J52 adicional; homologue esse formato com o banco.

**Retorno de transferências.** Use `parse_inter_account_return(conteudo_em_bytes, production=True)` para ler arquivos de fornecedores do Inter. Cada lote `046` do arquivo `107` traz A/B e pode incluir um C opcional, preservado sem interpretação em `raw_c_complement`; pagamentos com C ficam para conferência. [Detalhes](docs/pagfor-inter-retorno-segmento-c.md) A referência da empresa, a data efetiva, o valor efetivo, as ocorrências e o indicador `is_settled` estão em `resultado.batches[i].payments[j]`. Informe produção somente quando souber a origem do arquivo. [Manual Inter V1.21, seções 4–6](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=10)

A baixa automática cobre crédito em conta corrente Inter (forma `01`) com ocorrência exclusiva `00`, conta e documento identificados, referência única, valor integral e lote conciliado. Esse perfil exige finalidade `00005` ou `00010` e ISPB em B zerado ou correspondente ao Inter (`00416968`). TED (`03`) e Pix (`45`) ficam para conferência. O leitor rejeita arquivos com C ou Z. O manual lista C opcional, sem detalhar seus campos, e indica A/B para o retorno. A homologação com arquivo do banco permanece pendente. [Segmentos TED](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=13) · [Ocorrências do Inter](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=30)

**Retorno de boletos.** Use `parse_inter_boleto_return(conteudo_em_bytes)` para lotes `077/107/C/20/*/046`: formas `30` e `31` exigem `J → J52`, e a forma Pix QR `47` exige `J → J52 convencional → J52 Pix`. O resultado expõe dados do J, pagador e beneficiário do J52, o documento da empresa em J52.188–240, além de chave/URL e TXID no segundo J52 Pix. O leitor não aceita Z, J53, grupos fora de ordem, lote `HA` ou totais incompatíveis. Como o retorno Inter é periódico e não traz comprovante Z, `is_settled` permanece `False`, inclusive quando `production=True` e a ocorrência é `00`; concilie pelo Seu Número, código de barras e retorno homologado antes de qualquer baixa no ERP. [Manual Inter V1.21, retorno de boletos](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=22) · [Ocorrências](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=30)

**Retorno de concessionárias.** Use `parse_inter_concession_return(conteudo_em_bytes, production=True)` para o perfil de compatibilidade ACBr `077/107/C/20/11/046`. Cada lote contém exclusivamente O: código de barras, concessionária, vencimento, pagamento, valor, Seu Número, Nosso Número e ocorrências ficam em `resultado.batches[i].payments[j]`. O leitor preserva zeros à esquerda e múltiplos lotes, mas rejeita B, W, Z, serviço `22`, contagem física ou total monetário divergentes e ocorrência de lote `HA`. Um O de erro sem valor continua disponível para conferência.

Esse retorno agrega movimentos de um período e não garante relação um a um com a remessa. Portanto, `is_settled` permanece sempre `False`, inclusive com `production=True` e ocorrência `00`; concilie primeiro pelo Seu Número e homologue com um retorno real do convênio antes de qualquer baixa no ERP. [Composição e segmento O do Inter](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=10) · [Campos e trailer](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=28) · [Ocorrências](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=30)

`InterPagForGenerator().generate(remittance)` gera um lote de fornecedores (serviço `20`) para o banco `077`. Informe uma modalidade por lote, use `test_mode=False` e passe `agreement_code=""` para deixar o convênio em branco.

| Operação | Modelo | Forma | Dados específicos |
| --- | --- | --- | --- |
| Crédito em conta Inter | `AccountPayment` | `01` | Câmara `000`, sem modalidade nem finalidade. |
| TED | `AccountPayment` | `03` | Modalidade `TED`, finalidade de cinco dígitos e câmara `000` do manual Inter. O perfil ACBr também permite `018`. |
| DOC histórico | `AccountPayment` | `03` | Modalidade `DOC`, câmara `700`, finalidade de dois dígitos e valor abaixo de R$ 5.000,00. |
| Boleto | `BoletoPayment` | `30` ou `31` | O prefixo do código de barras seleciona título do Inter (`077`) ou de outro banco. |
| Cobrança com QR Code Pix | `BoletoPayment` | `47` | Informe `pix_key` (chave ou URL, até 79 posições). O `pix_txid` é opcional, aceita até 30 posições e fica em branco quando omitido. Cada cobrança gera J, J52 convencional e J52 Pix. |
| Transferência Pix por chave | `PixTransferPayment` | `45` | Telefone internacional, e-mail, CPF/CNPJ ou chave aleatória. O Inter usa a câmara `000`. |
| Transferência Pix por dados bancários | `PixTransferPayment` com `pix_key=None` | `45` | B05; informe favorecido, COMPE, agência, conta, tipo e ISPB. |
| Conta de concessionária ou tributo com código de arrecadação | `ConcessionPayment` | `11` | Um segmento O por conta. Use o código de barras de 44 dígitos iniciado por `8`, o nome da concessionária, as datas de vencimento e pagamento, o valor e a referência da empresa. |
| DARJ (perfil ACBr) | `DarjPayment` | `21` | Lote exclusivo com `darj_profile="acbr_compatibility"`; retorno N8 para conferência; sem manutenção ou baixa automática. |

O lote da forma `11` admite até 99.999 contas. O código de barras é fornecido pelo chamador e a validação verifica o tamanho, os dígitos e o prefixo. `payer_reference` e `our_number` preservam maiúsculas e minúsculas e aceitam até 20 posições ASCII. Omita `our_number` para deixar o campo em branco.

**Inter com vários lotes.** Use `generate_batches((remessa_a, remessa_b))` para reunir lotes com o mesmo cabeçalho e contexto. Com `layout="current_107"`, os lotes de conta/TED, boleto/QR, arrecadação e Pix usam `107/046` e podem compor o mesmo arquivo em lotes separados. Sem essa opção, o Pix usa `107/046` e as demais modalidades usam `103` de compatibilidade ACBr; cabeçalhos diferentes não são misturados. `tax_profile` e `darj_profile` são aplicados apenas aos lotes correspondentes; `dda` vale para a chamada inteira. `parse_inter_return` lê retornos atuais `107/046` de conta/Pix, boleto/QR e arrecadação em ordem, com todos os itens para conferência. A integração deve conferir duplicidades e totais: o leitor de conta preserva lotes com total divergente ou ilegível para análise, enquanto boleto e arrecadação rejeitam divergência quando os valores são legíveis. O aceite dos perfis e combinações depende de homologação. Exemplo: `python examples/generate_pagfor_inter.py --multilote-pix inter.rem`.

**Leiaute Inter 107/046.** Para conta/TED, boleto convencional ou com QR e arrecadação, chame `generate(remessa, layout="current_107")`. Para boleto, informe `boleto_documents=(documento,)` com um número de até 53 dígitos por pagamento para J52.188–240, independente de `payer_reference` no J; o pagador do J52 deve ser a empresa. A rota de conta/TED aceita `beneficiary_addresses=(endereco, ...)`, e todos os lotes aceitam `company_address=endereco`, ambos com `PostalAddress`. O header da empresa não tem campo de bairro e o recusa se informado. Para `generate_batches`, use `boleto_documents`, `beneficiary_addresses` e `company_addresses` com uma entrada por lote. A remessa padrão legada é preservada; tributos N e vínculo DDA/J53 não fazem parte do perfil atual. A comparação inicial usou o manual v1.20; consulte também a versão oficial v1.21 e confirme o leiaute contratado e a aceitação das modalidades. Exemplo: `python examples/generate_pagfor_inter.py --multilote-atual inter.rem`. [Manual Inter v1.21](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `InterPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil herdado do ACBr gera `077/103/C/22/21/000`, com indicador de débito em branco e trailers Inter normais. Receita, contribuinte, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`, DDA, Pix, conta, boleto ou arrecadação; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_inter.py --darj-acbr darj_inter.rem` e homologue o convênio antes de produção. [Writer Inter ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Inter.GravarTxtRemessa.pas) · [N8 base](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

Na transferência Pix por chave, o gerador segue o manual Inter V1.21 e usa arquivo `107` e lote `046`. Informe o CNPJ da empresa, agência `1` com DV `9`, conta com DV numérico e DV combinado em branco. Para o destino, use `IdentifiedParty(nome, documento)` com CPF ou CNPJ, inclusive CNPJ alfanumérico. O documento identifica o pagamento em A e deve coincidir com a chave quando esta for CPF/CNPJ. Pode informar `pix_txid` de até 35 posições e `ispb` com oito dígitos em B. Deixe `message=""`. A referência é opcional e aceita até 20 posições. Para a referência e o TXID, use letras ASCII, dígitos e espaços. [Manual de pagamentos Inter V1.21, seções 4 e 6](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=17)

**Pix por dados bancários (B05).** Passe `PixTransferPayment` com `pix_key=None`, `Beneficiary` e CPF/CNPJ numérico. A conta exige COMPE, agência e conta identificáveis, DVs numéricos para agência e conta, `account_type="01"` (corrente), `"02"` (pagamento) ou `"03"` (poupança), além de `ispb` com exatamente oito dígitos. O Inter grava câmara `000`, banco/agência/conta/nome no A e `B05 `, inscrição e TXID opcional no B. A mensagem e o DV combinado devem ficar vazios; `payment_account_number` não tem campo próprio neste leiaute. A tabela normativa manda deixar B.68–226 em branco, inclusive para B05; o tipo fica em A.200–201. O retorno expõe B05 para conferência e nunca dá baixa automática. Esta é uma extensão do manual V1.21, não uma paridade do escritor ACBr; homologue-a com o convênio antes de produção. [Manual Inter V1.21, Pix por dados bancários](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=20)

Para crédito em conta, TED, DOC, boletos, QR Code e concessionárias, o adaptador reproduz o escritor ACBr com arquivo `103` e lote `000`. O ACBr grava o nosso número do segmento O como texto. A homologação bancária está pendente. [Manuais CNAB do Inter](https://developers.inter.co/docs/cnab/manuais)

Com `PYTHONPATH=src`, execute `python examples/generate_pagfor_inter.py exemplo.rem` para gerar uma remessa fictícia de crédito em conta, `python examples/generate_pagfor_inter.py --pix-dados-bancarios pix.rem` para Pix B05, `python examples/generate_pagfor_inter.py --tributo darf darf.rem` para um tributo federal ou `python examples/generate_pagfor_inter.py --darj-acbr darj_inter.rem` para DARJ N8. `--concessionaria agua.rem` gera uma conta de água fictícia.

## PagFor Safra

`SafraPagForGenerator().generate(remittance)` gera um lote de fornecedores do banco `422` por arquivo. O adaptador segue o escritor ACBr `PagFor.Safra.GravarTxtRemessa.pas` com versão de arquivo `103`, lote `000` e serviço `20`. Informe o convênio em `Company.agreement_code`. Na conta da empresa, informe `BankAccount.account_type` e `account_number` com um a seis dígitos cada. Em pagamentos em conta (segmentos A e B), o número da conta do favorecido aceita até doze dígitos.

| Modalidade | Forma | Câmara | Finalidade em `AccountPayment.transfer_code` |
| --- | --- | --- | --- |
| Crédito em conta Safra | `01` | `000` | Omita a modalidade e a finalidade. |
| TED | `03` | `018` | Informe `transfer_method="TED"` e a finalidade de cinco dígitos. |
| DOC histórico | `03` | `700` | Informe `transfer_method="DOC"`, a finalidade de dois dígitos e valor inferior a R$ 5.000,00. |

Para crédito interno, o segmento B grava `AccountPayment.ispb` nas posições 233–240, completando o campo com zeros à esquerda. O valor padrão é `00000000`. Para TED e DOC, o campo fica em branco conforme o ACBr e ISPB informado é rejeitado, evitando perda silenciosa. Use uma modalidade por arquivo e `test_mode=False`. A homologação com o Safra está pendente. [Leiautes publicados pelo banco](https://www.safra.com.br/servicos/pessoa-juridica/cash-management.htm)

**Folha Produto 590.** `SafraPagForGenerator().generate_payroll(remittance)` emite somente inclusão de folha `422/103`, lote `C/30/01/046`, com A+B por empregado e fim obrigatório `CRLF + SUB`. Passe uma tupla exclusiva de `SafraPayrollPayment(AccountPayment(...), PostalAddress(...), employee_registration="", email="", mobile_phone="")`. Empresa e empregado devem ter conta `422`, câmara `"000"`, dígito de agência e dígito combinado em branco; a conta do empregado precisa ser a conta-salário habilitada no convênio. O endereço completo do empregado é obrigatório, inclusive complemento e bairro; o número usa até cinco dígitos. Matrícula, e-mail e celular de 11 dígitos são opcionais. O gerador rejeita `reference` repetida na mesma remessa/data; o chamador deve garantir a unicidade global para a data, inclusive entre arquivos e processos. TED, DOC, ISPB, complemento exclusivo do BB, DDA, Pix, boletos, tributos e mistura com fornecedor são rejeitados. Há no máximo 49.999 empregados por lote.

O tipo e o número de conta de pagamento informados são validados para evitar perda de dados. [Contas da folha Safra](docs/pagfor-safra-folha-contas.md).

`parse_safra_payroll_return(content, production=False)` lê o retorno exclusivo `422/103/C/30/01/046`, com `A+B` ou `A+B+Z`, e expõe documento, matrícula, e-mail e celular do empregado. A baixa (`is_settled=True`) exige `production=True`, ocorrência `00` isolada, Nosso Número, datas e valores efetivos coerentes, total do lote conciliado, portabilidade `NAO` e Z com autenticação/protocolo identificáveis e sem duplicidades no arquivo. Confirmações, devoluções, portabilidade, divergências e retornos sem Z permanecem para conferência. O leitor não transmite, cancela ou homologa o convênio: valide uma remessa e um retorno reais antes de produção. [Manual Safra Produto 590](https://www.safra.com.br/data/files/B0/45/B8/C1/8BC12810A19612F7E42EF9C2/Layout_de_Arquivo_Folha_CNAB_240_Safra_V202207_visaocliente.pdf#page=4)

Para baixa, os campos de ocorrência do arquivo, lote e Z devem estar vazios ou conter apenas `00` na primeira posição. Outros valores mantêm os pagamentos afetados para conferência; essa regra é conservadora e não atribui significado aos códigos. As ocorrências do cabeçalho e trailer do arquivo são expostas em `header_occurrences` e `trailer_occurrences`, com os valores brutos correspondentes em `raw_header_occurrences` e `raw_trailer_occurrences`. A interpretação efetiva deve ser homologada com o banco.

No segmento B da folha, `employee.occurrences` fica vazio: as posições finais aceitas pelo leitor incluem o ISPB e não devem ser interpretadas como códigos de ocorrência. Por compatibilidade, `employee.raw_occurrences` mantém os dez caracteres finais sem interpretá-los; o segmento completo também está em `employee.raw_segment_b`. O manual Safra estava indisponível na verificação desta correção; confirme o leiaute do convênio na homologação.

**Segmento B rico de compatibilidade ACBr.** Use a mesma classe `AcbrSupplierSegmentBPayment` documentada na seção Cresol. Para Safra, cada B rico preserva o corpo posicional comum até B.225; B.226 é branco, B.227–232 usa `government_unit_code` e B.233–240 usa `AcbrSupplierSegmentB.ispb`. Em TED e DOC (forma `03`), ISPB não é aceito. No crédito interno com B explícito, se o pagamento informar ISPB, ele deve constar igualmente em cada B. `beneficiary_notice` não é aceito neste perfil. A lista explícita permite zero, um ou vários B, mas a soma do lote continua sendo apenas a dos A. O perfil reproduz o writer ACBr e exige homologação Safra.

`parse_safra_account_return` converte A/B/C/D/5/Z pela base do ACBr, somente para conferência dos envelopes `422/103/C/20/<01|03>/000`. O contrato real de retorno para o serviço `20` continua pendente: o leitor não recebe `production`, não interpreta B Pix/D/5 e nunca dá baixa automática. [Evidências do retorno Safra](docs/pagfor-cobertura.md#retorno-em-conta-no-safra)

Para boletos em reais, passe um `BoletoPayment` por título com o código de barras de 44 dígitos, pagador e beneficiário. O gerador escolhe a forma `30` para títulos do Safra e `31` para os de outros bancos. Cada pagamento gera J e J52. Use `sacador_avalista` se houver.

Para cobranças Pix por QR Code (forma `47`), use `pix_key` para a chave do QR estático ou o endereço da cobrança dinâmica, e `pix_txid` quando informado no QR. Envie `barcode=""` para preencher o campo com espaços ou 44 zeros para preenchê-lo com zeros. Informe o valor a pagar em `payment_amount`. Um QR sem vencimento nem valor nominal aceita `due_date=None` e `title_amount=Decimal("0")`. A remessa contém J, J52 convencional e J52 Pix para cada cobrança, até 33.333 cobranças por lote.

`parse_safra_boleto_return(conteudo)` também lê, somente para conferência, `422/103/C/20/47/000`. Cada grupo deve conter J, J52 convencional e J52 Pix; este fica em `payment.pix_j52s` e expõe as partes, `pix_key` (132–210) e `pix_txid` (211–240). O lançamento continua com `is_settled=False`; baixa automática e homologação Safra permanecem pendentes.

O manual FEBRABAN publicado pelo Safra especifica o lote `040` para títulos na página 29. A conversão preserva o lote `000` gravado pelo ACBr. Confirme a versão aceita pelo convênio na homologação de boletos e QR Pix. [Padrão FEBRABAN publicado pelo Safra, páginas 14 e 29–32](https://www.safra.com.br/data/files/88/B0/1D/5B/F40F09108C3282097FFDF9C2/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf)

**Arrecadação de compatibilidade ACBr.** `SafraPagForGenerator().generate(remittance, concession_profile="acbr_compatibility", concession_service="22", concession_form="11")` gera lote exclusivo de `ConcessionPayment`, com um O `000` por conta e até 99.999 itens. O perfil aceita os códigos de serviço e forma enumerados pelo ACBr e mantém arquivo `103`, lote `000` e P014 em branco, como o escritor Delphi. A operação fica em `C`, o O em `000` e W, 5 e Z não são emitidos. O padrão FEBRABAN publicado pelo Safra prevê `C/22/11/012`, enquanto este perfil reproduz `C/22/11/000` do ACBr; portanto, ele não declara aceite bancário e exige homologação do convênio antes de produção. [Padrão FEBRABAN publicado pelo Safra, páginas 35–36 e campos G025/G029](https://www.safra.com.br/data/files/88/B0/1D/5B/F40F09108C3282097FFDF9C2/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=35) · [Cabeçalho Safra no ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Safra.GravarTxtRemessa.pas#L104-L125)

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `SafraPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil herdado do ACBr grava `422/103/C/22/21/000`, com indicador de débito em branco e trailers Safra normais. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`, arrecadação ou DDA; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_safra.py darj_safra.rem --darj-acbr` e homologue o convênio antes de produção. [N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

No QR estático, informe até 25 letras ASCII ou dígitos em `pix_txid`. O gerador preserva maiúsculas e minúsculas. Se o BR Code trouxer o marcador `***`, ou se o TXID for omitido ou vazio, as 30 posições do J52 Pix ficam em branco. No QR dinâmico, o campo CNAB aceita até 30 posições. [Manual de Padrões para Iniciação do Pix, seção 2.6.2](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf)

```text
python examples/generate_pagfor_safra.py pagamentos_safra.rem
python examples/generate_pagfor_safra.py folha_safra.rem --folha
python examples/generate_pagfor_safra.py boletos_safra.rem --boleto
python examples/generate_pagfor_safra.py pix_safra.rem --pix
python examples/generate_pagfor_safra.py contas_safra.rem --concessionaria
python examples/generate_pagfor_safra.py darj_safra.rem --darj-acbr
```

## PagFor HSBC (leiaute legado)

`parse_hsbc_return(conteudo, layout="acbr_compatibility")` lê lotes mistos de conta, boleto, arrecadação e tributos para conferência, preservando os registros originais. [Uso e limitações](docs/pagfor-hsbc-retorno-misto.md)

O J52 convencional preserva o `sacador_avalista` quando informado. A aceitação do leiaute legado e do complemento depende de homologação com o convênio.

`HsbcPagForGenerator().generate(remittance)` usa o arquivo e o lote versão `020`, com serviço de fornecedores `20`. No ACBr, o provedor `pagHSBC` corresponde a HSBC Banco de Investimento, código `269`. O código `399` corresponde a `pagKirtonBank`. A origem deve usar o código `269`.

`generate_batches` reúne lotes HSBC legados com opções por lote. Confirme a disponibilidade do serviço e a combinação de modalidades com o convênio. [Uso e limites](docs/pagfor-hsbc-multilote.md)

| Entrada | Forma | Registros por pagamento |
| --- | --- | --- |
| `AccountPayment`, crédito interno, câmara `000` | `01` | A e B |
| `AccountPayment`, TED (câmara `018`) ou DOC histórico (câmara `700`) | `03` | A e B |
| `BoletoPayment`, boleto convencional próprio ou de outro banco | `30` ou `31` | J e J52 com pagador e beneficiário |
| `ConcessionPayment`, arrecadação de concessionária | `13` | O |

Use uma modalidade por arquivo. Em pagamentos em conta, informe a referência com até 16 caracteres. O leiaute preserva o DV da conta e reserva espaços para os DVs de agência e combinado. Para TED e DOC, use as finalidades de cinco e dois dígitos, respectivamente. O DOC histórico aceita até R$ 4.999,99.

O J reserva espaços para o nosso número. O O aceita `our_number` opcional de até 19 posições e preserva maiúsculas e minúsculas no nome ASCII da concessionária. Os valores monetários no A e no J ocupam 13 dígitos em centavos. O valor no O e o total do lote ocupam 15. A validação do código de barras é estrutural.

Este adaptador gera remessas do leiaute legado com `test_mode=False`. A homologação bancária e o suporte a Pix seguem pendentes.

**DARJ (N8, perfil ACBr).** Use uma tupla exclusiva de `DarjPayment` e chame `HsbcPagForGenerator().generate(remessa, darj_profile="acbr_compatibility")`. O perfil reproduz o writer genérico do ACBr em `269/020/C/22/21/020`, com indicador de débito em branco e a reserva HSBC `00000000  S` no lote. Receita, CPF/CNPJ, inscrição estadual, documento de origem, valores, vencimento, período/parcela e referências seguem o N8 compartilhado. Ele não combina com `tax_profile`; o retorno N8 é lido para conferência; manutenção e baixa automática não são cobertas. Gere somente um arquivo fictício com `python examples/generate_pagfor_hsbc.py --darj-acbr darj_hsbc.rem` e homologue o convênio antes de produção. [N8 do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) · [Testes posicionais](tests/test_pagfor_acbr_darj.py)

```text
python examples/generate_pagfor_hsbc.py concessionaria_hsbc.rem
python examples/generate_pagfor_hsbc.py --darj-acbr darj_hsbc.rem
```

## Executar os exemplos

Na raiz do repositório, execute os comandos para o seu terminal.

**PowerShell**

```powershell
$env:PYTHONPATH = 'src'
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
python examples/generate_pagfor_darf_banco_do_brasil.py
python examples/generate_pagfor_gps_banco_do_brasil.py
python examples/generate_pagfor_darf_simples_banco_do_brasil.py
python examples/pagfor_bb_darj.py
python examples/pagfor_bb_ipva.py
python examples/pagfor_bb_dpvat.py
python examples/pagfor_bb_licenciamento.py
python examples/generate_pagfor_bradesco.py
python examples/generate_pagfor_caixa.py
python examples/generate_pagfor_itau.py
python examples/generate_pagfor_santander.py
python examples/generate_pagfor_santander.py --ted-conta-pagamento
python examples/generate_pagfor_santander.py --licenciamento-correios licenciamento_ficticio.rem
python examples/generate_pagfor_sicoob.py
python examples/generate_pagfor_sicredi.py
python examples/generate_conemb31.py
```

**Bash**

```bash
export PYTHONPATH=src
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
python examples/generate_pagfor_darf_banco_do_brasil.py
python examples/generate_pagfor_gps_banco_do_brasil.py
python examples/generate_pagfor_darf_simples_banco_do_brasil.py
python examples/pagfor_bb_darj.py
python examples/pagfor_bb_ipva.py
python examples/pagfor_bb_dpvat.py
python examples/pagfor_bb_licenciamento.py
python examples/generate_pagfor_bradesco.py
python examples/generate_pagfor_caixa.py
python examples/generate_pagfor_itau.py
python examples/generate_pagfor_santander.py
python examples/generate_pagfor_santander.py --ted-conta-pagamento
python examples/generate_pagfor_sicoob.py
python examples/generate_pagfor_sicredi.py
python examples/generate_conemb31.py
```

Os exemplos usam dados fictícios e gravam `efd_icms_ipi.txt`, `pagamentos_bb.rem`, `boletos_bb.rem`, `pix_bb.rem`, `pagfor_darf_bb.cnab`, `pagfor_gps_bb.cnab`, `pagfor_darf_simples_bb.cnab`, `pagfor_bb_darj.rem`, `pagfor_bb_ipva.rem`, `pagfor_bb_dpvat.rem`, `pagfor_bb_licenciamento.rem`, `pagamentos_bradesco.rem`, `pagamentos_caixa.rem`, `pagamentos_itau.rem`, `pagamentos_santander.rem`, `pagamentos_sicoob.rem`, `pagamentos_sicredi.rem` e `conemb31.txt`, respectivamente, no diretório atual.

Para escolher o caminho da remessa, passe-o como argumento ao exemplo de DARF comum, GPS, DARF Simples, DARJ, IPVA, DPVAT, licenciamento, Bradesco, Caixa, Itaú, Santander, Sicoob ou Sicredi.

```text
python examples/generate_pagfor_darf_banco_do_brasil.py minha_remessa_darf.cnab
python examples/generate_pagfor_gps_banco_do_brasil.py minha_remessa_gps.cnab
python examples/generate_pagfor_darf_simples_banco_do_brasil.py minha_remessa_darf_simples.cnab
python examples/pagfor_bb_darj.py minha_remessa_darj.rem
python examples/pagfor_bb_ipva.py minha_remessa_ipva.rem
python examples/pagfor_bb_dpvat.py minha_remessa_dpvat.rem
python examples/pagfor_bb_licenciamento.py minha_remessa_licenciamento.rem
python examples/generate_pagfor_bradesco.py minha_remessa_bradesco.rem
python examples/generate_pagfor_caixa.py minha_remessa_caixa.rem
python examples/generate_pagfor_itau.py minha_remessa_itau.rem
python examples/generate_pagfor_santander.py minha_remessa_santander.rem
python examples/generate_pagfor_sicoob.py minha_remessa_sicoob.rem
python examples/generate_pagfor_sicredi.py minha_remessa_sicredi.rem
```

## Validação e homologação

A validação da EFD no PVA está pendente. Importe o arquivo gerado em uma base de testes do PVA e confira os registros, a apuração e o inventário antes de considerar o uso fiscal.

As remessas de exemplo do Banco do Brasil são geradas em modo de teste. A homologação bancária está pendente e deve ser feita com o Banco do Brasil para o convênio que será usado em produção. A aceitação de dados PIX no J52 com a forma 31 depende dessa homologação.

A homologação das remessas de DARF comum, GPS, DARF Simples, DARJ, IPVA, DPVAT e licenciamento com o Banco do Brasil é obrigatória antes do uso em produção.

A homologação da remessa Multipag Bradesco está pendente. Homologue o arquivo e as modalidades com o Bradesco para o convênio antes do uso em produção.
