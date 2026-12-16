# CNAB 240 Multilote — Design

## Objetivo

Permitir que um único arquivo CNAB 240 contenha mais de um lote de pagamentos
já suportado pelo mesmo adaptador, começando por Santander e Sicoob.

## Escopo da primeira entrega

- Nova API `generate_batches(...)` em `SantanderPagForGenerator` e
  `SicoobPagForGenerator`.
- Cada item continua sendo uma `PaymentRemittance` homogênea e já válida para
  o gerador normal.
- As remessas devem compartilhar empresa, sequência de arquivo, data/hora de
  geração e ambiente.
- O arquivo final contém um header, um ou mais lotes e um trailer de arquivo.
- Cada lote conserva serviço, forma, versão, detalhes, sequenciais e trailer
  que já teria quando gerado isoladamente.

## Fora de escopo

- Misturar bancos, empresas, ambientes ou dados de arquivo distintos.
- Pix Santander e rotas que usam cabeçalho contratual próprio.
- BB, Bradesco, Caixa, Itaú, Banrisul e Sicredi nesta primeira etapa.
- Alterar os contratos existentes de `generate(...)`.

## Arquitetura

O núcleo receberá blocos de lote físicos já validados: header de lote,
detalhes e trailer de lote. Ele apenas renumerará o campo de lote nas posições
4--7, de `0001` a `9998`, e emitirá o trailer do arquivo com a quantidade de
lotes e de registros físicos corretas. Assim, regras de modalidade e total de
cada banco permanecem nos escritores existentes.

Os adaptadores validam todas as remessas antes de montar o arquivo. Para
reaproveitar os validadores atuais, cada remessa é construída pelo caminho
interno já usado na geração de um lote; dela se extrai o bloco de lote e se
preserva o header comum. Qualquer erro, inclusive no segundo lote, retorna um
diagnóstico sem conteúdo parcial.

## Regras físicas

- `9999` continua reservado ao trailer de arquivo; o máximo é 9.998 lotes.
- O trailer de arquivo grava a quantidade de lotes nas posições 18--23 e de
  registros físicos nas posições 24--29 (numeração humana; índices Python
  `17:23` e `23:29`).
- O total físico inclui header e trailer de arquivo.
- Todos os registros seguem com 240 caracteres ASCII e CRLF.
- Com uma única remessa, `generate_batches((remittance,))` é idêntico a
  `generate(remittance)`.

## Riscos e limites

O CNAB permite vários lotes, mas a aceitação de modalidades e contratos
permanece responsabilidade do convênio bancário. Esta entrega preserva os
perfis que já funcionam isoladamente; não habilita um perfil novo.
