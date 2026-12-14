# Banrisul PagFor — Pix por QR Code

## Intenção

Adicionar a remessa BanriPag de Pix por QR Code na forma `47`, usando o
modelo público `BoletoPayment` e sem duplicar a montagem CNAB 240 já comum ao
projeto.

## Fonte e decisão

O [manual oficial BanriPag CNAB 240](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf)
define, para **Pagamento de PIX por QRCode**, um `J` e um `J-52 PIX`
obrigatórios. A tabela separa esse fluxo puro do título híbrido, que leva
também o `J-52` convencional. Portanto, a forma `47` desta entrega tem
exatamente dois detalhes físicos por pagamento: `J` e `J52 Pix`.

## Objetivos

- Aceitar QR estático e dinâmico em `BoletoPayment` quando `pix_key` ou
  `pix_txid` estiverem presentes.
- Gerar o lote `C/20/47/107`, com um `J` e um único `J52 Pix` por pagamento.
- Reutilizar o serializador compartilhado de J/J52, estendendo-o somente para
  os campos opcionais que o BanriPag permite no QR.
- Preservar os boletos convencionais nas formas `30` e `31` sem mudança de
  bytes.
- Tornar o parser de retorno estrito para o QR puro: forma `47` aceita um
  único J52 Pix, preserva-o para conferência e nunca liquida automaticamente.

## Contrato

- `pix_key` recebe uma chave estática Pix ou URL dinâmica com domínio e
  caminho; aceita `https://` para a URL dinâmica e ocupa J52 `[131:210]`.
- QR estático exige `pix_txid`; QR dinâmico pode omiti-lo. Quando informado,
  o TXID é ASCII imprimível com até 30 posições e ocupa J52 `[210:240]`.
- O QR aceita `barcode=""`, 44 espaços ou 44 zeros. Ausência serializa 44
  espaços em J `[17:61]`; os 44 zeros são preservados. Não aceita um código
  de barras de título para evitar enviar uma identidade financeira que não se
  aplica ao QR.
- `beneficiary_name` e `beneficiary=IdentifiedParty("", "")` podem ser
  vazios no QR, conforme as exceções do manual. O pagador continua obrigatório.
- Os campos financeiros do J permanecem obrigatórios: vencimento, valor
  nominal positivo, data de pagamento e valor de pagamento positivo. Desconto
  e acréscimo seguem o serializador existente.
- `sacador_avalista` é rejeitado no QR porque não há J52 convencional nessa
  modalidade.
- O J usa movimento `000`; o J52 Pix usa movimento `01`, identificação `52`,
  sequência física consecutiva e somente o J entra no total financeiro.
- A forma `47` é exclusiva do lote. O teto atual de 49.999 pagamentos se
  mantém, pois cada QR produz dois detalhes físicos.

## Fora de escopo

- Título híbrido com J52 convencional adicional.
- Cancelamento, manutenção, baixa automática ou conciliação automática de
  QR Pix.
- Inferir chave, URL, TXID, valor, vencimento ou dados do pagador a partir do
  BR Code ou de serviços externos.
- Garantir aceitação sem homologação do convênio BanriPag.

## Critérios de aceite

- Testes RED e GREEN cobrem QR estático e dinâmico, offsets, sequências,
  trailers, totais e o caso de beneficiário opcional.
- Testes rejeitam chave/TXID incompletos ou inválidos, TXID ausente em QR
  estático, barcode não canônico, campos financeiros inválidos,
  sacador/avalista e mistura com formas convencionais, sem arquivo parcial.
- A forma `47` de retorno exige um J52 Pix, permanece em conferência e
  rejeita um segundo J52.
- O exemplo CLI gera uma remessa QR fictícia; README e matriz de cobertura
  declaram a homologação obrigatória.
