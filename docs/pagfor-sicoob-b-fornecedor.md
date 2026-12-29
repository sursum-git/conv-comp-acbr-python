# Pagamentos em conta Sicoob e complemento B

O gerador Sicoob produz o segmento B próprio para pagamentos convencionais em
conta. A opção `AccountPayment.bb_conventional_b` é exclusiva do Banco do Brasil
e deve permanecer `False` para fornecedores e folha Sicoob. Se for informada
com outro valor, a remessa é recusada sem gerar um arquivo parcial; o diagnóstico
identifica o campo e a referência do pagamento.

Para informar dados adicionais no B Sicoob, use `AcbrSupplierSegmentBPayment` e
selecione o leiaute adequado ao convênio. A aceitação dos dados bancários deve
ser homologada com a cooperativa.
