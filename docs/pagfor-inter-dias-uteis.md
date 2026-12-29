# Datas de pagamento no perfil atual Inter

No perfil `layout="current_107"`, pagamentos em conta ou TED, boletos
convencionais e arrecadação não aceitam data de pagamento em sábado ou domingo.
A validação abrange cada pagamento do lote; um erro impede a geração do arquivo.
Transferências Pix e pagamentos de QR Pix podem usar essas datas. A folha já
exige dias úteis para débito e crédito.

A biblioteca não possui calendário bancário de feriados: a integração deve
conferi-los antes do envio. A regra segue a seção 2 do [manual Inter CNAB 240
v1.21](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=5).
O perfil ACBr 103 e as demais validações de cada modalidade não foram alterados.
