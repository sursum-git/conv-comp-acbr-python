# Retorno Banrisul com J52 Pix

O leitor `parse_banrisul_boleto_return` expõe o complemento Pix em `payment.pix_j52`: na forma 47, ele é o único J52; nas formas 30 e 31, quando existem dois J52, o segundo é interpretado como Pix. Essa interpretação é uma hipótese baseada na ordem da tabela do manual: ambos os segmentos têm o mesmo identificador, e o leitor não valida essa hipótese. O conteúdo de cada J52 a partir da posição 15 continua disponível em `payment.raw_j52`.

Os dados Pix são apresentados para conferência, sem confirmar a liquidação: `payment.is_settled` permanece falso nesses casos. A leitura não comprova que o banco aceitou uma remessa ou realizou o pagamento.

O gerador já oferece QR puro na forma 47, com um J e um J52 Pix. O [manual BanriPag de 29/01/2025](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56#page=5) também prevê o conjunto de três segmentos J, J52 convencional e J52 Pix para títulos com QR Code. A geração e o cancelamento desse conjunto de três segmentos ainda não estão habilitados: é necessário confirmar com o banco a forma de lançamento e os dados exigidos para essas operações.

Para CNPJ alfanumérico na remessa de boletos, consulte [as regras do Banrisul](pagfor-banrisul-boleto-cnpj-alfanumerico.md).
