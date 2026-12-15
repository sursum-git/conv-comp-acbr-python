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
- `ispb` é recusado no B05 nesta entrega. A rota 888 exige uma definição
  homologada para A.21--23 no manual BanriPag atual; não será inferida.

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
23 posições de destino. O nome ocupa A.44--73.

Após o prefixo comum do segmento B, o conteúdo é:

```text
B05  + inscrição(15) + TXID(35) + tipo(2) + espaços(54) + espaços(4) + espaços(99)
```

O gravador completa B.227--232 com seis espaços e B.233--240 com oito
espaços. A inscrição é o tipo (`1` ou `2`) seguido do CPF/CNPJ preenchido à
esquerda até 14 posições.

## Variantes deliberadamente diferidas

- B05 por ISPB/câmara `888`: o BanriPag 10.10 exige ISPB em B.233--240, mas
  não fixa de modo inequívoco o valor de A.21--23 quando a instituição não
  possui COMPE. Implementar somente com remessa aceita ou orientação do
  convênio.

## Compatibilidade e qualidade

Os caminhos B01--B04 devem permanecer byte a byte inalterados. Os testes
devem cobrir offsets de A/B, tipos 01/02/03, totais, mistura de B05 com Pix por
chave e rejeições atômicas. README e matriz de cobertura precisam descrever
o suporte e as duas variantes diferidas. A suíte integral deve passar antes
da publicação em `master`.
