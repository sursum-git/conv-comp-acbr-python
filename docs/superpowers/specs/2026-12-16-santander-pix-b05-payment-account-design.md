# Pix B05 Santander para conta de pagamento — Desenho

## Objetivo

Permitir Pix Santander por dados bancários para uma conta de pagamento
(`BankAccount.account_type="02"`) sem alterar a saída existente de Pix por
chave, conta corrente ou poupança.

## Regras confirmadas

- A rota é de fornecedores `033/C/20/45/031`, com câmara `009`; não é o
  serviço `23` reservado à TED para conta de pagamento.
- A conta de pagamento gera três detalhes físicos, na ordem `A`, `B`, `C`.
- O segmento A usa o banco COMPE do favorecido, agência `00000 `, conta com
  doze zeros e dois espaços; o propósito complementar fica em branco.
- O B é `B05`: inscrição do favorecido, TXID vazio, mensagem opcional e
  `02` nas posições 128--129; não aceita ISPB.
- O C é obrigatório: três espaços, 110 zeros, número numérico de conta de
  pagamento com exatamente 20 posições e 93 espaços.
- Os sequenciais físicos aumentam por segmento e os trailers contam todos os
  detalhes, mas o total financeiro conta cada Pix uma vez.

As regras vêm do manual Santander CNAB 240 para Pagamento a Fornecedores v11.7,
seções de Pix e conta de pagamento, e preservam a representação já usada para
TED em conta de pagamento no adaptador.

## API Python

```python
account = BankAccount(
    "001", "", "", "", "",
    account_type="02",
    payment_account_number="00000000000000004567",
)
payment = PixTransferPayment(
    beneficiary=Beneficiary("Favorecido", "01234567890", account),
    payment_date=date(2026, 12, 15),
    amount=Decimal("25.13"),
    reference="PIX-CONTA-01",
    pix_key=None,
)
SantanderPagForGenerator().generate(remittance)
```

## Validações

- A conta de pagamento exige `payment_account_number` numérico de 20 dígitos.
- `pix_key` deve ser `None`; a conta de pagamento não altera Pix por chave.
- `ispb` e `pix_txid` devem permanecer vazios no B05.
- O banco de destino não pode ser `000`.
- Pix B05 comum e de conta de pagamento podem compartilhar `C/20/45/031`,
  desde que a quantidade física de detalhes não ultrapasse 99.999.
- Falhas devem ser atômicas: nenhum conteúdo parcial é devolvido.

## Fora de escopo

- Homologação do convênio Santander ou confirmação bancária de produção.
- Pix por chave, ISPB, QR Code, retorno e baixa automática.
- Alterar a rota TED `C/23/03/031` já existente.
