# Pix por chave de compatibilidade ACBr para Unicred

## Intenção

Converter a remessa Pix por chave que o escritor Delphi da Unicred já
serializa, sem transformar essa paridade de fonte em promessa de aceite pelo
banco.

## Decisão

`UnicredCooperativaPagForGenerator.generate()` receberá
`pix_profile="acbr_compatibility"`. O perfil será opt-in, aceitará somente
`PixTransferPayment` homogêneo e manterá o comportamento atual de rejeitar Pix
sem esse perfil.

O perfil gera arquivo `136/103`, lote `C/20/45/042`, P014 em branco e A+B por
pagamento. O A reutiliza o formato CNAB 042; o B reproduz a fonte ACBr:
tipo de chave, espaço, inscrição, TXID de 30, mensagem de 65, chave de 99,
UG em branco e ISPB de oito posições.

## Limites

O incremento aceita chaves telefone, e-mail, CPF/CNPJ e aleatória (`01`–`04`)
e dados bancários (`05`). Para `05`, `pix_key=None` exige `Beneficiary` com
conta; o B fica com chave vazia e não exige `account_type`, pois a fonte
Delphi não o serializa. QR Code, DDA, retorno e baixa automática permanecem
fora do perfil. `Beneficiary` pode informar os campos de conta no A;
`IdentifiedParty` usa destino zerado nas chaves `01`–`04`, exatamente porque a
fonte Delphi não impõe a semântica contratual desses campos. O adaptador usa
a câmara `009` como convenção e exige confirmação do convênio.

O lote admite até 49.999 pagamentos (99.998 detalhes). A fonte pública não
define aceite, roteamento ou convenção da Unicred: serviço, forma e convênio
precisam ser homologados antes de produção.

## Reuso

`_TransferBatch042` passará a aceitar opcionalmente um serializador Pix e o
encaminhará para `_account_or_boleto_details`. A Unicred fornecerá apenas o
montador A/B, reutilizando `_segment_a`, `_transfer_b_fields` e o envelope 042.
Sicredi e os demais adaptadores preservam o comportamento atual.

## Critérios de aceite

- Os bytes de cabeçalho/lote, A e B refletem o escritor ACBr, inclusive P014,
  TXID, mensagem, chave, UG e ISPB.
- Os cinco tipos de Pix, totais, sequenciais, limite e erro atômico são
  testados.
- O perfil é separado de Unimed Lavras, arrecadação O e do modo padrão.
- Exemplo e documentação deixam explícita a ausência de homologação.
