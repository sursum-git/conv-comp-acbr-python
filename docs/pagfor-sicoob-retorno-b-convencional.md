# Segmento B convencional no retorno Sicoob

O guia Sicoob G101 e o escritor ACBr usam posições diferentes para o endereço
no B convencional de transferência em conta e TED. O guia usa rua 33–67,
número 68–72, complemento 73–87, bairro 88–102 e cidade 103–117. O ACBr usa
rua 33–62, número 63–67, complemento 68–82, bairro 83–97 e cidade 98–117.

Para preservar os arquivos já gerados, `SicoobPagForGenerator.generate` e
`generate_batches` mantêm o endereço ACBr por padrão. Para usar G101, informe
`supplier_b_layout="sicoob_g101"`; a opção vale para B convencionais com ou
sem `AcbrSupplierSegmentBPayment`, inclusive quando envolvido em
`AcbrSupplierSegmentCPayment`. No multilote a opção vale para toda a chamada.
O perfil G101 aceita rua de até 35 e cidade de até 15 caracteres; valores maiores
são rejeitados sem truncamento. B Pix e folha mantêm seu próprio leiaute.

Os leitores `parse_sicoob_account_return` e `parse_sicoob_return` preservam o
B bruto por padrão, sem interpretar o endereço: `payment.beneficiaries` fica
vazio. Para ler seus campos, escolha explicitamente `supplier_b_layout="sicoob_g101"`
ou `supplier_b_layout="acbr_compatibility"`, conforme o arquivo do convênio.
Se o banco devolver o B da remessa padrão da biblioteca, use a opção ACBr no
leitor. `payment.beneficiary_layout` identifica a interpretação aplicada e
`payment.raw_b_complements` conserva os bytes. A interpretação automática ACBr
foi retirada após a identificação da divergência de leiaute.

`payment.beneficiaries` mantém a ordem dos Bs convencionais de fornecedores e
expõe inscrição, endereço, vencimento, valores e código documental. Em cada B,
`occurrences` fica vazio e `raw_occurrences` mantém os dez caracteres finais,
que incluem campos de serviço e ISPB. B Pix e folha não preenchem a tupla.
Essas opções não alteram as regras de baixa automática. Confira remessa e
retorno reais antes de homologar cada convênio.

[Guia Sicoob, seções 7.3 e G101](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0#page=48)
· [Writer Sicoob ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas#L175-L216)
· [Testes](../tests/test_pagfor_sicoob_g101.py)
