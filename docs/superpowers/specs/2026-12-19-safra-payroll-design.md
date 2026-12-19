# Safra: remessa de folha CNAB 240

## Objetivo

Gerar uma remessa de inclusão de folha Safra Produto 590 para integração
programática, sem alterar a remessa de fornecedores já existente.

## Escopo

- arquivo `422`, versão `103`, lote `C/30/01/046`;
- um lote de folha com segmentos A e B por empregado;
- modelo explícito que combina o pagamento em conta, endereço obrigatório e
  dados opcionais do empregado;
- header de lote com o literal `HD01`, trailers Safra e encerramento
  `CRLF + SUB`;
- exemplo executável, documentação e testes posicionais.

## Fora de escopo

- retorno, baixa automática, cancelamento, manutenção ou exclusão de folha;
- TED, DOC, boleto, Pix, tributos, DDA e multilote;
- confirmação de aceite bancário ou homologação de convênio.

## Regras confirmadas

O manual Produto 590 define arquivo `422/103`, lote `C/30/01/046`, segmento
A de crédito em conta-salário Safra, B com CPF/CNPJ e endereço, e finalização
do arquivo com `CRLF + SUB`. O endereço do empregado é obrigatório; o campo
de matrícula, e-mail e celular é opcional. Há no máximo 49.999 empregados
porque cada um ocupa A+B.

Fonte: [Layout de Arquivo Folha CNAB 240 Safra](https://www.safra.com.br/data/files/B0/45/B8/C1/8BC12810A19612F7E42EF9C2/Layout_de_Arquivo_Folha_CNAB_240_Safra_V202207_visaocliente.pdf).

## Decisões

- A API será `SafraPagForGenerator.generate_payroll(remittance)`.
- `SafraPayrollPayment` envolve um `AccountPayment`, para reaproveitar valor,
  data, favorecido e referência sem sobrecarregar a remessa genérica.
- Somente crédito interno para banco `422`, câmara `000`, sem TED/DOC, ISPB ou
  campos exclusivos de outros bancos será aceito.
- O serializador será específico de folha; o adaptador Safra de fornecedor não
  será reutilizado porque usa serviço, versão e campos de B diferentes.
- A saída será estruturalmente validada e explicitamente marcada como pendente
  de homologação real no Safra.

## Risco aceito

Não há arquivo homologado do convênio do usuário nem retorno disponibilizado.
A entrega não interpreta ocorrências nem assume que um arquivo estruturalmente
válido foi aceito pelo banco.
