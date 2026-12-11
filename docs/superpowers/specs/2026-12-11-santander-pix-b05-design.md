# Pix Santander por dados bancários (B05) — desenho

## Objetivo

Adicionar ao adaptador Santander o Pix por dados bancários que o ACBr chama de
`tcpDadosBancarios`: um `PixTransferPayment` com `pix_key=None` gera segmentos
A/B na forma `45`, serviço `20`, câmara Pix `009` e iniciação B `05`.

O incremento segue o comportamento atualmente seguro do ACBr e do leiaute
Santander: conta corrente. Ele não altera a semântica de `pix_key=None` em
outros bancos.

## Entrada e seleção

- O B05 é selecionado **somente** no Santander quando `pix_key is None`.
- Exige `Beneficiary` com `BankAccount`, CPF/CNPJ do favorecido e banco COMPE
  de três dígitos diferente de `000`.
- Aceita `account_type=None` ou `"01"`; ambos significam conta corrente.
  O campo B.128–226 fica em branco, cujo padrão no leiaute é corrente.
- `ispb` deve estar ausente na primeira entrega B05. O encaminhamento só por
  ISPB é previsto pelo manual, mas requer acordo de representação de A.21–23
  e homologação Santander.
- `pix_txid` deve estar vazio; B.33–67 é reservado para QR Code neste perfil.
  `message` permanece a informação livre B.68–127 e aceita até 60 posições.

## Serialização

Segmento A preserva a estrutura Pix atual: câmara `009`, COMPE, agência,
conta e DVs. Letras na conta/DV seguem a normalização Pix já aplicada pelo
adaptador Santander.

No segmento B:

| Posições | Conteúdo |
| --- | --- |
| 15–16 | `05` (dados bancários) |
| 18–32 | tipo e CPF/CNPJ do favorecido |
| 33–67 | espaços |
| 68–127 | mensagem opcional |
| 128–226 | espaços (conta corrente padrão) |
| 227–232 | espaços |
| 233–240 | `00000000` para rota COMPE |

O caminho por chave (01/02/03/04) deve permanecer byte a byte inalterado.

## Limites deliberados

- Conta poupança (`03`) requer finalidade complementar `PP` no segmento A;
  o escritor Santander do ACBr atual não a emite para B05. Ela é rejeitada
  explicitamente nesta entrega.
- Conta de pagamento (`02`) requer Segmento C e a conta creditada de 20
  posições. O modelo atual não carrega esse dado; a base ACBr também não tem
  seleção/validação segura e repete o sequencial ao escrever C. Ela é
  rejeitada até uma API e homologação específicas.
- Rota sem COMPE, somente ISPB, é adiada pelo mesmo motivo de homologação.

## Homologação

A remessa B05 deve ser homologada no convênio Santander antes do uso em
produção. A homologação precisa confirmar ao menos a aceitação de A/B na forma
45 para conta corrente e a representação contratada de banco COMPE, agência,
conta e DVs. Poupança, conta de pagamento/segmento C e rota somente por ISPB
permanecem fora desta entrega e não podem ser inferidas como suportadas a
partir de uma homologação de conta corrente.

## Evidência

O manual Santander CNAB 240 v11.7 descreve A/B Pix, B05 e as notas G032–G035,
incluindo conta corrente como padrão de B05 e a exigência de C para conta de
pagamento: [segmentos A/B](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=14) · [notas G032–G035](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=47).
O ACBr converte `tcpDadosBancarios` em `05` e escreve o B Pix no Santander:
[conversão](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas#L1054-L1064)
e [writer Santander](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas#L206-L322).
