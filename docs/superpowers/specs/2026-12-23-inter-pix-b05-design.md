# Pix Inter por dados bancários (B05)

## Decisão

Implementar o B05 do Manual CNAB 240 Pagamentos Inter V1.21 (10/02/2026), como extensão do manual e não como paridade do escritor ACBr.

## Contrato

- Entrada: `PixTransferPayment` com `pix_key=None`, `Beneficiary`, CPF/CNPJ numérico, `BankAccount.account_type` `01`, `02` ou `03`, e `ispb` de oito dígitos.
- Envelope: arquivo `107`, lote `C/20/45/046`, câmara `000`.
- A: COMPE `21–23`, agência/DV/conta/DV `24–42`, espaço em `43`, nome `44–73`, documento `178–191`, ISPB `192–199` e tipo `200–201`.
- B: `05 ` em `15–17`, inscrição em `18–32`, TXID opcional em `33–67`, branco em `68–226` e ISPB em `233–240`.
- Retorno: o parser existente expõe os campos de A/B e mantém `is_settled=False` para Pix.

## Limites

`message`, DV combinado e `payment_account_number` não têm campo no contrato e são rejeitados. A tabela 6.3 prevalece sobre a nota editorial ambígua: B.128–226 fica em branco. Cancelamento B05 não é implementado porque o manual não documenta comando de remessa.

Fonte: [Manual CNAB 240 Pagamentos Inter V1.21, pp. 17–20](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=17).
