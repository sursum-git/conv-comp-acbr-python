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
