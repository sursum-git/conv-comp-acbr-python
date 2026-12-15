# Pix Banrisul por dados bancários — desenho

## Objetivo

Adicionar ao `BanrisulPagForGenerator` a iniciação Pix por dados bancários
(`B05`) quando `PixTransferPayment.pix_key` for `None`, sem alterar a
serialização existente de Pix por chave (`B01` a `B04`).

## Escopo entregue

- O B05 aceita somente `Beneficiary` com `BankAccount`, CPF ou CNPJ, nome e
  conta COMPE significativa.
- A remessa usa forma `45`, serviço `20`, versão de lote `107` e câmara
  `009`.
- O segmento A leva banco COMPE, agência, DVs, conta e nome do favorecido.
- O segmento B grava `B05 `, inscrição, TXID opcional de até 35 posições,
  tipo de conta e os campos reservados em branco.
- Tipos aceitos: `01` (conta corrente), `02` (conta de pagamento) e `03`
  (poupança), conforme o domínio explícito de B.68--123 no BanriPag 10.10.
- O B05 com `ispb` aguarda homologação da rota `888`.

## Contrato de entrada e validação

`pix_key=None` seleciona B05. O favorecido deve ser `Beneficiary`; não é
aceito `IdentifiedParty`. `bank_code`, `branch_number` e `account_number`
devem ser numéricos, completos e diferentes de zero. A conta usa a mesma
regra Banrisul do pagamento convencional para o DV combinado: `None`, espaço
ou `"0"`. Nome e CPF/CNPJ são obrigatórios e significativos. `message` deve
ficar vazio; `pix_txid` é opcional e comporta no máximo 35 posições.

## Layout

O A usa a câmara `009`; depois dela, concatena o banco COMPE de três posições
e o resultado de `_account(..., allow_blank_branch_digit=True)`, totalizando
23 posições de destino. O nome ocupa A.44--73. Para o banco `041`, a agência tem até quatro dígitos significativos e a conta tem até nove. Com o preenchimento à esquerda, A.24–28 começa por `0` e A.30–41 começa por `000`.

Após o prefixo comum do segmento B, o conteúdo é:

```text
B05  + inscrição(15) + TXID(35) + tipo(2) + espaços(54) + espaços(4) + espaços(99)
```

O gravador completa B.227--232 com seis espaços e B.233--240 com oito
espaços. A inscrição é o tipo (`1` ou `2`) seguido do CPF/CNPJ preenchido à
esquerda até 14 posições.

## Variante pendente de homologação

Na câmara `888`, uma observação do leiaute anterior indica `000` em A.21–23.
O BanriPag 10.10 descreve esse campo como o COMPE do favorecido no B05 e
prevê o ISPB em B.233–240. Para instituições sem COMPE, a implementação
aguarda remessa aceita ou confirmação do convênio sobre o uso de `000`. [Leiaute anterior, nota de A.21–23](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BRR_-_Layout_FEBRABAN_CNAB_240.pdf?cache=20#page=13)

## Compatibilidade e qualidade

Os caminhos B01--B04 devem permanecer byte a byte inalterados. Os testes
devem cobrir offsets de A/B, tipos 01/02/03, totais, mistura de B05 com Pix por
chave e rejeições atômicas. README e matriz de cobertura precisam descrever
o suporte e a variante pendente de homologação. A suíte integral deve passar antes
da publicação em `master`.
