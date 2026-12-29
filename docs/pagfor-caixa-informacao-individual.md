# Informação individual nos pagamentos em conta Caixa

`CaixaPagForGenerator.generate(remessa, payment_messages=("NF 123", None))`
informa A.32 de cada pagamento em conta, na ordem da remessa. Cada texto tem
até 40 posições; `None` mantém o campo original. Para múltiplos lotes, use
`generate_batches(remessas, payment_messages=(("NF 123",), None))`.

O recurso cobre as formas 01, 03, 05 e 41 do serviço 20. Guia judicial usa o
mesmo campo para o identificador e é rejeitada se receber mensagem. As demais
modalidades também são rejeitadas quando recebem uma mensagem. Para contas de
recursos vinculados, a Caixa pode exigir conteúdo específico; o integrador deve
atender às condições do convênio e homologar o arquivo no banco.

No retorno, o texto de A.178–217 é preservado em `payment.information`. Se o
banco devolver esse campo preenchido, o pagamento permanece para conferência
com `is_settled=False`.

Fontes: [manual Caixa MO37270, A.32](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=16)
e [gravador ACBr Caixa](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.GravarTxtRemessa.pas#L199-L248).
