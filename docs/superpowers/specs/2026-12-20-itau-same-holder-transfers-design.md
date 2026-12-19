# Transferências Itaú SISPAG: poupança e mesma titularidade — desenho

## Objetivo

Ampliar `ItauPagForGenerator` para emitir as formas SISPAG `05`, `06` e
`43` usando o `AccountPayment` já público, sem criar uma nova classe nem
alterar os bytes das formas existentes `01`, `03` e `41`.

## Formas e API

| Forma | Situação | Dados exigidos |
| --- | --- | --- |
| `05` | Crédito em conta-poupança Itaú | Banco `341`, `account_type="03"`, câmara `000`, sem modalidade/finalidade/ISPB. |
| `06` | Crédito em conta-corrente Itaú da própria empresa | Banco `341`, CPF/CNPJ normalizado igual ao da `Company`, conta corrente (`None` ou `"01"`), câmara `000`, sem modalidade/finalidade/ISPB. |
| `43` | TED externa da própria empresa | Banco COMPE externo, CPF/CNPJ normalizado igual ao da `Company`, conta corrente (`None` ou `"01"`), `transfer_method="TED"`, finalidade TED de cinco dígitos e câmara `000`. |

Para poupança, a forma `05` prevalece mesmo que o CPF/CNPJ seja o da
empresa: a forma `06` é exclusiva de conta-corrente. O documento é comparado
depois da validação/normalização CNAB, não como texto livre.

`account_type="02"`, número bruto de conta de pagamento e `ispb` não têm
contrato nesta rota convencional e devem falhar em vez de serem ignorados.
Poupança externa também falha. DOC de mesma titularidade (forma `07`) fica
expressamente fora desta entrega e falha, para não ser serializado
incorretamente como DOC de fornecedor (`03`).

## Serialização e limites

As três formas continuam no lote `C/20/<forma>/040`, com A/B, sequência,
trailer e totalização já compartilhados. `ItauInvoicePayment` continua sendo
um invólucro de `AccountPayment`; o C permanece após A/B nas formas `06` e
`43`. A poupança `05` rejeita faturas: o manual SISPAG lista C para crédito
em conta-corrente, cheque, OP, DOC e TED, mas não para poupança.

O leitor de retorno já aceita `05`, `06` e `43`; esta entrega não altera a
política conservadora de baixa. A manutenção SISPAG `517`, `519` e `999`
também será habilitada para as três formas no mesmo layout A das formas
`01`/`03`/`41`: o manual v086 permite manutenção em A sem excluí-las e o
writer ACBr não cria um segmento especial.

## Fora do escopo

- DOC de mesma titularidade (`07`), folha, OP e conta-investimento;
- Segmento C de faturas para poupança `05`;
- novo modelo público ou inferência por nome/conta;
- homologação, transmissão ou promessa de aceite bancário.

## Evidências

- Manual SISPAG Itaú v086: lista as formas `05`, `06` e `43` no catálogo de
  pagamentos de fornecedores e diferencia as modalidades de mesma
  titularidade; o mesmo material inclui a manutenção A para essas formas.
- O leitor já enumera `05`/`06` como internas e `43` como TED externa.
- O manual restringe o uso de C às formas de crédito em conta-corrente e TED
  entre as novas formas, por isso `05` é rejeitada com faturas.
- O escritor atual do ACBr usa A/B convencionais para pagamentos em conta;
  esta mudança preserva essa estrutura e somente classifica a forma do lote.

Manual oficial: <https://www.itau.com.br/media/dam/m/3b9688b3979b4016/original/Layout-de-Arquivos_CNAB-Versa-o-086_SISPAG.pdf>
