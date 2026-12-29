# CNPJ alfanumérico no QR Pix Santander

Os campos de identificação do pagador e beneficiário no J52 de QR Pix
aceitam CNPJ com 12 caracteres ASCII maiúsculos ou dígitos e dois dígitos
finais. A biblioteca valida o formato, sem calcular os dígitos verificadores.
O código da chave ou endereço do QR continua com sua validação própria.

No bloqueio e desbloqueio com o perfil `structural`, o J52 é preservado.
A exclusão Pix por arquivo continua indisponível. O retorno preserva as
inscrições para conferência, sem baixa automática. A aceitação da inclusão,
da manutenção e do retorno deve ser homologada com a instituição.

O writer Santander chama o [J52](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L350-L365)
do [escritor-base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L542-L585),
que grava as duas inscrições com `tcStrCNPJ`. [Manutenção Pix Santander](pagfor-santander-pix-manutencao.md)
