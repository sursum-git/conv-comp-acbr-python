# Itaú SISPAG — IPTU, ISS e tributos municipais

## Intenção

Permitir a remessa Itaú de IPTU, ISS e outros tributos municipais com código de barras, na forma `19`, sem confundir essa modalidade com a conta de concessionária da forma `13`.

## Decisão

Criar o modelo público `MunicipalTaxPayment` com `barcode`, `taxpayer_name`, `due_date`, `payment_date`, `payment_amount` e `payer_reference`. O adaptador Itaú o seleciona explicitamente e gera `C/22/19/030` com segmento O. `ConcessionPayment` continua exclusivamente na forma `C/20/13/030` e conserva todos os bytes atuais.

O modelo é genérico para permitir reaproveitamento futuro por outros bancos, mas a serialização desta entrega é somente do Itaú.

## Contrato de remessa

- Aceita código óptico de 44 posições ou linha digitável de 48, ambos numéricos, de segmento municipal `81`.
- O primeiro recorte aceita somente identificador de valor `6` ou `8`: permite validar o DV e confrontar o valor embutido com `payment_amount` antes da transmissão. Identificadores `7` e `9` ficam fora do escopo porque não carregam valor em reais verificável.
- O segmento O reutiliza o formato compartilhado: barcode 18–65, contribuinte 66–95, vencimento 96–103, `REA`, valor 122–136, pagamento 137–144, nota fiscal zero, Seu Número 175–194 e 216–240 em branco.
- O header do lote deixa 223–230 em branco e o trailer O mantém quantidade de moeda zerada em 42–56.
- A classe mantém o cabeçalho de arquivo `081` do perfil ACBr já adotado pelo gerador Itaú. O manual público SISPAG declara `080`; a aceitação da versão `081` para a forma 19 precisa ser homologada no convênio.

## Manutenção

`ItauScheduleInstruction("19", nosso_numero, "cancel")` gera movimento `999`, e `action="reschedule"` gera `519` com nova data em O.137–144. A manutenção usa `C/22/19/030`, zera os totais financeiros e grava o Nosso Número em O.216–230.

## Reaproveitamento

- Extrair o conteúdo comum do segmento O para um helper privado, mantendo o final legado da forma 13 e usando espaços no final da forma 19.
- Reutilizar `_collection_barcode48`, `_confirmed_barcode`, `_record`, `_finish_transfer_file` e o caminho de manutenção de O.
- Não mudar o parser de retorno: ele já lê `C/22/19` e mantém a baixa existente.

## Fora de escopo

- Indicadores de valor `7` e `9`, GNRE/forma `91`, alteração de valor `517`, campos fiscais adicionais e qualquer inferência de município a partir do código livre.
- Alterar a forma 13, mudar globalmente o cabeçalho Itaú para `080` ou declarar homologação bancária concluída.

## Critérios de aceite

- Testes RED/GREEN cobrem 44 e 48 dígitos, posições O, lote, trailers, valores e sequência.
- Testes cobrem segmento não municipal, DV/valor incompatível, barcode inválido, dados obrigatórios e mistura atômica de formas.
- Testes cobrem `999` e `519` da forma 19, incluindo serviço `22`, O.137–144 e O.216–230.
- A regressão preserva byte a byte a forma 13 existente.
