# Endereço no pagamento de folha Banrisul

Informe o endereço opcional do empregado no segmento B usando
`BanrisulPayrollPayment(pagamento, purpose="12", address=endereco)`, com
`endereco` do tipo `PostalAddress`. O gerador também aceita esse campo na
folha em `generate_batches` e na exclusão de folha. Para excluir, informe o
mesmo endereço da inclusão original.

O endereço ocupa as posições 33 a 127 do B. O número é alinhado à direita com
zeros, conforme o writer ACBr; os demais campos seguem o formatador compartilhado
do componente. Se o endereço não for informado, os bytes anteriores continuam
inalterados. O manual indica campos obrigatórios para o B convencional, mas não
esclarece a obrigatoriedade de cada campo para folha; confirme os dados exigidos
pelo convênio e homologue a remessa e a exclusão antes de produção.

[Writer Banrisul ACBr, segmento B](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Banrisul.GravarTxtRemessa.pas#L265-L335)
· [Manual BanriPag, segmento B](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=15)

No retorno de folha, `payment.beneficiary` disponibiliza os campos do B
convencional, incluindo endereço, vencimento e valor nominal. O campo é `None`
quando o banco não envia B; `raw_b_complement` continua disponível. A posição
230 do A é exposta em `payment.beneficiary_notice`. Os últimos bytes do B
permanecem brutos em `beneficiary.raw_occurrences`; por conterem campos próprios
do Banrisul, `beneficiary.occurrences` permanece vazia. A mesma leitura está
disponível no retorno financeiro misto. O B Pix não é interpretado como B
convencional e a folha continua exclusivamente para conferência.

Quando houver autenticação, `payment.authentication.raw_record` preserva as 240
posições originais do segmento Z, inclusive áreas que o leitor não interpreta.
Essa preservação também se aplica aos demais leitores que compartilham a
autenticação Banrisul; não altera as regras de baixa.
