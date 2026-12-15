# Itaú SISPAG — GNRE e tributos com código de barras

## Intenção

Permitir que o adaptador Itaú gere e mantenha pagamentos GNRE e demais tributos estaduais com código de barras, na forma \`91\`, sem sobrecarregar a forma municipal \`19\` ou a de concessionárias \`13\`.

## Decisão

Adicionar o modelo público \`GnrePayment\` com \`barcode\`, \`taxpayer_name\`, \`due_date\`, \`payment_date\`, \`payment_amount\`, \`payer_reference\`, \`state\`, \`revenue_code\` e \`invoice_number\`. O adaptador Itaú o seleciona explicitamente e produz \`C/22/91/030\` com segmento O. A manutenção reutiliza \`ItauScheduleInstruction(payment_form="91", ...)\` para os movimentos \`517\`, \`519\` e \`999\` já suportados pelo SISPAG.

\`state\` e \`revenue_code\` não são serializados; eles tornam verificável a única regra condicional do banco: em GNRE-SP com receita \`10009.9\` o número de nota fiscal é obrigatório. A API aceita a receita como seis dígitos (\`100099\`) ou na grafia fiscal \`10009.9\`.

## Contrato de remessa

- A inclusão aceita código óptico de 44 posições ou linha digitável de 48 posições, numéricos, iniciados por \`8\`, com indicador de valor \`6\` ou \`8\`, DVs válidos e valor conciliado com \`payment_amount\`.
- O segmento O preserva o barcode recebido em 18–65, grava contribuinte em 66–95, vencimento em 96–103, \`REA\`, quantidade de moeda zero em 107–121, valor em 122–136 e pagamento em 137–144.
- A nota fiscal numérica ocupa 163–171. Para \`state="SP"\` e receita \`10009.9\`/\`100099\`, ela é obrigatória e tem até nove dígitos; nos demais casos a remessa grava nove zeros e rejeita uma nota não zerada.
- \`payer_reference\` é obrigatório e ocupa Seu Número (175–194). Os campos exclusivos de retorno permanecem em branco, conforme a picture alfanumérica do manual.
- O header é \`C/22/91/030\`. O trailer O tem total financeiro em 24–41, 15 zeros de quantidade de moeda em 42–56 e 174 brancos em seguida.
- A forma \`91\` aceita as manutenções \`517\` (alteração de valor), \`519\` (reagendamento) e \`999\` (exclusão), com segmento O e serviço \`22\`.

## Reaproveitamento

- \`GnrePayment\` é um modelo separado para que futuros bancos possam reutilizá-lo sem inferir GNRE a partir de \`ConcessionPayment\`.
- A validação normalizada de arrecadação em 44/48 posições sai do caminho municipal e passa para \`_itau_collection\`; IPTU/ISS e GNRE usam a mesma regra de DV e valor.
- O serializador privado de segmento O recebe os campos que variam por modalidade, preservando byte a byte as saídas existentes de \`ConcessionPayment\` e \`MunicipalTaxPayment\`.
- O retorno já reconhece \`C/22/91/030\`. Esta entrega não habilita baixa automática para GNRE sem uma amostra real homologada.

## Divergência deliberada do ACBr

A fonte ACBr fixada mapeia GNRE para forma \`91\`, mas o seu trailer legado usa 18 zeros fora do perfil de concessionárias. O manual SISPAG v086 atual define o trailer comum de contas/tributos com código de barras, incluindo 15 posições de quantidade de moeda. A implementação segue o manual bancário atual: 15 zeros para \`91\`. Isso requer homologação do convênio, tal como os demais perfis Itaú.

## Fora de escopo

- Envio da GNRE à SEFAZ, geração da guia ou validação do XML da GNRE.
- Inferência de estado, receita ou número de nota a partir do barcode.
- Baixa automática de retornos GNRE e alteração de qualquer parser existente.
- Alterar os bytes das formas Itaú \`13\` e \`19\`.

## Critérios de aceite

- Testes RED/GREEN cobrem o modelo público, O completo, header, trailer, sequência, 44/48 dígitos e nota fiscal especial.
- Testes cobrem receita/UF/nota inválidas, barcode/DV/valor inválidos, dados obrigatórios e falha atômica no segundo item.
- Testes cobrem \`517\`, \`519\` e \`999\` para a forma \`91\`, incluindo serviço \`22\` e totais zerados.
- Exemplo executável e documentação pública explicam a forma \`91\`, a regra SP/\`10009.9\`, a divergência do ACBr e a necessidade de homologação.

