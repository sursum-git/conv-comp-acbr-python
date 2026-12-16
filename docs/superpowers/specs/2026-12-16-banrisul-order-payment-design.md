# Ordem de Pagamento Banrisul — desenho

## Objetivo

Gerar a inclusão de Ordem de Pagamento (OP à disposição) do BanriPag no
CNAB 240, forma `10`, sem aceitar uma conta bancária fictícia do favorecido.

## API

- `PostalAddress` é um valor reutilizável com logradouro, número, complemento,
  bairro, cidade, CEP e UF.
- `BanrisulOrderPayment` recebe `IdentifiedParty`, agência Banrisul de saque,
  endereço, vencimento, valor nominal, data/valor do pagamento e referência.
- A OP não reutiliza `AccountPayment(transfer_method="OP")`: esse tipo não
  possui os campos obrigatórios do segmento B e manterá a rejeição atual.

## Serialização

- O lote é `C/20/10/107` e contém somente OPs.
- O segmento A fixa banco favorecido `041`, agência `0AAAA`, conta/DVs zerados
  e câmara `000` como valor canônico do adaptador. O manual informa que a
  câmara não é validada para OP.
- O segmento B grava CPF/CNPJ, endereço, CEP, UF, vencimento e valor nominal;
  abatimento, desconto, mora e multa ficam zerados. Código/documento do
  favorecido, aviso e áreas reservadas ficam em branco/zero conforme o manual.
- A data de pagamento deve ser igual ou posterior à geração da remessa.

## Limites deliberados

- Não há alteração de data, exclusão nem segmento C nesta entrega.
- O retorno existente continua apenas para conciliação manual. A ocorrência
  posterior `03` de saque de OP depende de configuração do convênio.
- A aceitação em produção continua dependente de homologação BanriPag, inclusive
  formato físico/terminador do arquivo.

## Evidência

O manual BanriPag v10.10 define forma `10`, banco `041`, agência `0AAAA`,
conta zerada, data de pagamento e o segmento B com endereço/vencimento/valor
nominal: [manual oficial](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf#page=11).
