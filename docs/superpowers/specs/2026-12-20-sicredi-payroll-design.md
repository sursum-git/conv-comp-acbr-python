# Folha salarial Sicredi: desenho

## Objetivo

Adicionar à classe `SicrediPagForGenerator` uma remessa dedicada de folha
salarial e sua exclusão, sem mudar o comportamento dos perfis Sicredi já
publicados.

## Perfil

- Arquivo: banco `748`, versão `082`.
- Lote: operação `C`, serviço `30`, forma `01`, versão `042`.
- Cada empregado gera obrigatoriamente A seguido de B.
- Aceita somente `AccountPayment` para uma conta Sicredi (`748`), câmara
  `000`, sem TED, DOC, Pix, ISPB ou conta de pagamento/poupança.
- O favorecido deve ser `Beneficiary` com CPF de 11 dígitos. A abertura da
  conta salário é contratual e deve ser conferida na homologação bancária.
- A referência é opcional; quando informada, é ASCII imprimível,
  identificável, alinhada à esquerda, ocupa até 20 posições e não pode se
  repetir dentro da mesma remessa.
- O convênio da empresa ocupa as posições 33–39; as 13 posições seguintes
  ficam em branco.
- O lote aceita até 10.000 empregados.

## Serialização

O perfil reutiliza a infraestrutura CNAB 240 compartilhada, mas possui uma
subclasse própria para impedir o reaproveitamento acidental de regras de
fornecedores:

- A usa referência de 20 posições, câmara `000`, banco destino `748`, campos
  opcionais em branco e notificação em branco na posição 230.
- B usa somente CPF, com o bloco final `000000` + `00000000` exigido pelo
  manual de folha.
- O trailer de lote totaliza A e B e grava 18 zeros de quantidade de moeda;
  o aviso de débito de seis posições permanece em branco.

## Cancelamento

`generate_payroll_cancellation(remittance)` cria uma nova remessa contendo
somente os empregados a cancelar. Mantém a estrutura e os totais da remessa
recebida e altera apenas A.15–17 de `000` para `999`; B é preservado. O
chamador fornece novo NSA e data/hora em `PaymentRemittance` e deve usar os
dados da inclusão antes do débito.

## Fora do escopo desta entrega

- Leitura de retorno de folha `082/C/30/01/042`, que precisa validar A/B/Z e
  não é compatível com o leitor Sicredi atual `089/C/20/*/045`.
- Arquivo multilote (o manual permite até 70 lotes, mas esta API gera um
  lote por arquivo, como os demais perfis simples).
- Conferência automática de a conta do empregado ser conta salário: essa
  informação não existe no modelo de conta atual.

## Fonte e homologação

O manual público de Folha de Pagamento CNAB 240 Sicredi v10.1 (2025) é a
fonte posicional desta implementação. Ele apresenta uma nota interna que
menciona outro número de versão em um trecho; as tabelas de registros fixam
`082` e `042`, que são as versões adotadas aqui. Uma remessa e um retorno
reais homologados continuam obrigatórios antes de produção.

Fonte: <https://www.sicredi.com.br/media/produtos/filer_public/2025/03/06/manual_folha_de_pagamento_cnab_240_v10_1.pdf>
