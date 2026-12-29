# Conta de origem Safra para fornecedores

Nos perfis Safra de fornecedores, boleto, Pix QR, arrecadação e tributos, `Company.bank_account.account_type` continua obrigatório e é gravado em seis posições antes do número da conta, conforme o escritor ACBr. Use o tipo numérico informado pelo banco, como `"27"`, e o número de conta de até seis dígitos.

Deixe `payment_account_number=None`: o perfil não tem posição separada para esse campo e agora rejeita o valor que seria descartado. A regra também vale para arquivos multilote. A folha Produto 590 usa uma representação diferente e mantém suas próprias validações. Homologue os perfis com o convênio antes de produção.

[Escritor Safra ACBr, headers de arquivo e lote](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Safra.GravarTxtRemessa.pas#L69)
