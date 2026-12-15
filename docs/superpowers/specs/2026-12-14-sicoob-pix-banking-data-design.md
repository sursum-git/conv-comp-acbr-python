# Pix Sicoob por dados bancários — desenho técnico

## Objetivo

Adicionar ao gerador PagFor Sicoob a iniciação Pix por dados bancários
(`G100=05`), selecionada por `PixTransferPayment.pix_key=None`, sem mudar a
API pública nem o comportamento das chaves Pix `01` a `04`.

## Fonte e contrato

O [guia Sicoob CNAB 240 v3.32](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240%2BPiloto.pdf/53ce530c-54ee-7952-32fb-3e5f2f2a57a9?download=true&t=1747666535910&version=2.0)
define `G100=05` para dados bancários no lote `C/20/45/045`.

O chamador fornece um `Beneficiary` com CPF/CNPJ e `BankAccount` completo. A
conta tem banco, agência, DVs, número e `account_type` igual a `01` (corrente),
`02` (pagamento) ou `03` (poupança). O A continuará com câmara `009`, dados da
conta do destino e G031 nas posições 178–217: 38 espaços seguidos do tipo de
conta em 216–217.

O B05 será:

- G100 em 15–17: `05 `;
- inscrição do favorecido em 18–32;
- TXID opcional em 33–67, até 35 posições;
- 60 espaços em 68–127;
- tipo da conta em 128–129 e 97 espaços até 226;
- seis zeros em 227–232 e oito espaços em 233–240.

O guia informa que o TXID é desconsiderado nessa transferência, mas permite seu
preenchimento. `message` precisa ser `""`, pois G101 informação 11 deve ficar
vazia. `ispb` é rejeitado: B.233–240 é reservado a CNAB, não há rota de ISPB
nesse perfil. O tipo em B deve sempre repetir o de A, embora o A prevaleça em
caso de divergência.

## Implementação e reuso

`_segments()` já monta o lote, o A e a conta corretamente. `_pix_b()` ganhará
apenas uma ramificação para `pix_key is None`, reutilizando
`_transfer_txid_message_fields()` para o TXID e preservando
`_transfer_b_fields()` sem alterações para as chaves `01`–`04`.

Não será criada nova classe, enumeração ou rota de envio. O contrato genérico
de `PixTransferPayment` já documenta essa seleção.

## Validações e homologação

O caminho B05 exige os mesmos dados de favorecido/conta que o Pix existente,
tipo de conta válido e CPF/CNPJ significativo. Rejeita conta incompleta,
`message` preenchida, ISPB, TXID inválido e chave vazia. Um erro não devolve
arquivo parcial.

Antes do uso em produção, a remessa deve ser habilitada e homologada no
convênio Sicoob do cliente. A implementação não presume aceitação de um
convênio que não tenha Pix habilitado.
