# Cancelamento de arrecadação Sicredi

## Intenção

Permitir cancelar agendamentos Sicredi de contas e tributos com código de
barras por meio do segmento O. O ERP poderá reemitir somente os pagamentos
selecionados, no mesmo padrão de cancelamento já oferecido para A/B e J/J52.

## Estado atual

`SicrediPagForGenerator.generate_cancellation()` aceita uma inclusão atual
`089/045` de A/B ou `089/040` de J/J52, reenvia os itens selecionados com
movimento `999`, recalcula sequência, total e NSA. O adaptador já lê retorno
atual de arrecadação O/Z em `089/C/22/11/012`, mas o cancelador rejeita O.
O gerador local de O ainda reproduz o perfil ACBr legado `082/042`.

## Abordagens consideradas

1. Converter a remessa legada `082/042` para o perfil atual: arriscaria
   alterar campos e versões sem confirmação do convênio.
2. Criar uma API de cancelamento separada: duplicaria seleção, NSA e trailers.
3. Estender a API existente para aceitar O atual isolado: escolhida. O guia
   manda reenviar apenas O, mudar `000` para `999` e usar o próximo NSA.

## Desenho escolhido

`generate_cancellation()` continuará com a mesma assinatura. Além de A/B e
J/J52, reconhecerá lote único `748/089/C/22/11/012` composto somente por O.
Cada O deve ser inclusão sem ocorrências, ter código de arrecadação numérico
de 44 posições iniciado por `8`, concessionária identificável, datas válidas,
valor positivo, documento bancário e reservado vazios. A referência empresarial
é opcional no guia: só o O selecionado precisa tê-la preenchida, alinhada e
única na inclusão. W, Z, FGTS/complementos e qualquer perfil legado serão
recusados. O lote aceita no máximo 10.000 O.

Os O escolhidos saem na ordem física da inclusão, com sequência reiniciada em
1, movimento `999` apenas nas posições 15–17, novo NSA e totais físicos e
financeiros recalculados. A referência empresarial em 123–142 é a chave de
seleção; como o Nosso Número deve estar vazio, não será inferida outra chave.

## Layout confirmado

O guia atual Sicredi descreve O para pagamento de contas e tributos com
código de barras: movimento em 15–17, código em 18–61, referência da empresa
em 123–142, documento do banco em 143–162, reservado em 163–230 e ocorrências
em 231–240. A seção de cancelamento determina reenviar somente os registros
selecionados e mudar `000` para `999`, com NSA sucessor. O retorno atual
adotado pelo pacote valida `089/C/22/11/012`; é o único perfil de entrada
aceito nesta extensão.

Fonte: [CNAB 240 PagFor Sicredi, seções 5.8 e 6](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor).

## Fora de escopo

- Gerar ou converter uma inclusão O atual a partir da remessa ACBr `082/042`.
- Cancelar O com W/FGTS, sem referência empresarial selecionável ou de lote múltiplo.
- Inferir a confirmação `BF` sem retorno real.
- Alterar os fluxos existentes A/B e J/J52.
- Prometer homologação com a cooperativa.

## Critérios de aceitação

- Uma inclusão atual com O selecionados gera cancelamento O-only com `999`,
  sequências, NSA, total e contagens corretos.
- A ordem da seleção do chamador não altera a ordem física da saída.
- Um O inválido, referência selecionada ambígua, complemento, total, envelope ou perfil
  incorreto é recusado sem gerar conteúdo parcial.
- A/B e J/J52 continuam compatíveis.
- A documentação informa a diferença entre o cancelador atual e a remessa
  legada e exige homologação/retorno BF real.
