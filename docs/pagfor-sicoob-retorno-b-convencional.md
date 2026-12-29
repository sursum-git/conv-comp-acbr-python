# Segmento B convencional no retorno Sicoob

Os leitores `parse_sicoob_account_return` e `parse_sicoob_return` expõem
`payment.beneficiaries` para os segmentos B convencionais dos lotes de
fornecedores `C/20`, exceto Pix. A tupla mantém a ordem e a sequência dos
segmentos e expõe inscrição, endereço, vencimento, valor nominal, abatimento,
desconto, juros, multa e código documental. Os dados originais continuam em
`payment.raw_b_complements`.

O leitor reutiliza a estrutura de B convencional do ACBr. O fim do B inclui
campos de serviço e ISPB: `occurrences` fica vazio e `raw_occurrences` mantém
os dez últimos caracteres sem atribuir-lhes significado de ocorrência.
Segmentos que não estejam no formato convencional permanecem disponíveis no
campo bruto. Folha e Pix mantêm seus próprios formatos e não preenchem essa
tupla. A leitura adicional não altera as regras de baixa automática.

A disposição segue o escritor ACBr e o manual de fornecedor disponível; é
necessário conferir a remessa e o retorno reais do convênio para homologação.
[Fonte Sicoob ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.GravarTxtRemessa.pas#L175-L216)
· [Manual Sicoob](https://www.sicoob.com.br/documents/2066009/200082199/Manual_de_importacao_de_arquivos_CNAB_240%2B5.pdf/f132e689-bd2a-4001-dc57-0ecbe5e0dc78?download=true&t=1716405175833&version=1.0#page=17)
· [Testes](../tests/test_pagfor_sicoob_return_b_fields.py)
