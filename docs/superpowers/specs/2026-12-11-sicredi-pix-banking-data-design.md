# Sicredi — Pix por dados bancários (iniciação 05)

## Intenção

Permitir que o PagFor Sicredi gere Pix por dados bancários quando a chave não
é usada, aproveitando a conta já presente em `Beneficiary` e sem alterar as
remessas Pix por chave existentes.

## Objetivos

- Selecionar a iniciação Pix `05` com `PixTransferPayment.pix_key=None`,
  exclusivamente no adaptador Sicredi.
- Exigir `Beneficiary` com conta do destino, `account_type` `01`, `02` ou
  `03`, e ISPB de oito dígitos.
- Manter o segmento A da forma `20/45` com banco, agência, conta e dígitos do
  favorecido; gerar o B posicional exigido pelo manual atual do Sicredi.
- Reutilizar um helper de Pix para o bloco de 24 posições
  `CPF/CNPJ normalizado + ISPB + tipo de conta`, disponível para outros
  adaptadores quando seus manuais confirmarem o mesmo contrato.
- Preservar byte a byte a saída das iniciações por chave `01`–`04`.

## Abordagens consideradas

1. **Usar `pix_key=None` e o leiaute atual do Sicredi — escolhida.** O campo
   já é opcional em tempo de execução, a ausência de chave distingue a
   iniciação `05` sem introduzir outro modelo e o manual define todos os
   campos necessários.
2. **Criar uma nova classe ou uma flag de modalidade.** Seria mais explícito,
   mas duplicaria os mesmos dados de `PixTransferPayment`, `Beneficiary` e
   `BankAccount`, além de aumentar a API pública sem necessidade.
3. **Imitar o escritor ACBr sem ajuste.** O fonte fixado do ACBr usa
   `PixTXID`, `PixMensagem` e `PixChave` em larguras que não colocam o bloco
   obrigatório em 68–91. O manual vigente e uma correção registrada no fórum
   ACBr indicam as posições corretas; a implementação deve priorizar o
   leiaute bancário e documentar a divergência.

## Contrato e validações

- A anotação pública de `PixTransferPayment.pix_key` passa a admitir `None`.
  Para os demais bancos, `None` continua inválido pelos seus fluxos atuais.
- No Sicredi, somente `pix_key is None` seleciona tipo `05`; string vazia e
  chaves inválidas continuam retornando diagnóstico de `pix_key`.
- A iniciação `05` exige `Beneficiary`, não `IdentifiedParty`; exige conta,
  campos bancários válidos, `account_type` exatamente `01`, `02` ou `03`, e
  `ispb` numérico de exatamente oito posições, diferente de `00000000`. Os
  demais dados da conta usam as validações CNAB já existentes. Para manter a
  compatibilidade do Pix Sicredi, `account_digit=" "` é normalizado para `0`
  antes de montar A; o usuário continua responsável por informar o DV real.
- `pix_txid` continua opcional e ocupa 33–62; texto em `message` é rejeitado
  nessa modalidade, pois o espaço disponível em 63–67 não comporta o contrato
  de mensagem de 65 posições das chaves comuns.
- As chaves estáticas existentes continuam aceitando somente seus tipos
  atuais; `ispb` nelas permanece inválido.

## Layout

O registro B tem 240 posições:

- 14: `B`; 15–16: `05`; 17: branco.
- 18–32: indicador e CPF/CNPJ do favorecido, pelo helper de inscrição atual.
- 33–62: TXID opcional; 63–67: brancos.
- 68–91: CPF/CNPJ em 14 posições (CPF com zeros à esquerda), ISPB em oito e
  tipo de conta em duas.
- 92–240: brancos.

O A usa a câmara `009` e os dados bancários reais do favorecido. Cada
pagamento continua emitindo A+B, portanto sequenciais, trailers e totalização
seguem a infraestrutura Pix Sicredi atual.

## Fora de escopo

- Endereço ou campos financeiros do B convencional.
- Mudanças em Pix de outros bancos, inclusive tipo `05` onde o manual não foi
  validado.
- Leitor de retorno, cancelamento e alegação de homologação bancária.

## Critérios de aceitação

- CPF e CNPJ, os três tipos de conta, ISPB com zero à esquerda e TXID opcional
  ocupam as posições corretas em A/B de 240 bytes.
- Lote misto de chave estática e iniciação `05` conserva sequência, trailers e
  soma dos valores.
- Chaves 01–04 conservam o conteúdo anterior.
- Conta ausente/inválida, tipo de conta inválido, ISPB ausente ou inválido,
  mensagem incompatível e favorecido sem conta retornam erro atômico com a
  referência do item.
- A documentação registra a divergência do ACBr e a homologação pendente.

## Fontes

- [Manual PagFor Sicredi, segmento B Pix e notas G022–G024](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor)
- [Escritor Sicredi do ACBr, revisão 2784a56](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas#L276-L349)
- [Registro da correção de tipo 05 no fórum ACBr](https://www.projetoacbr.com.br/forum/topic/72207-acbrpagfor-segmento-b-para-pagamento-pix-tipo-05-banco-sicredi/)

## Resultado da implementação

O núcleo foi entregue em `fdc20ef599a20b613d7a992ed7bf0f1d8999f9e1`.
No RED, 10 testes falharam como esperado e 61 passaram. Após implementar
a iniciação `05`, os 71 testes do Sicredi e os 3.279 da suíte completa
passaram com `-W error -p no:cacheprovider`. A comparação de 10 remessas
por chave com a base `e5d05a4` confirmou igualdade byte a byte.

A revisão independente aprovou o núcleo sem achados críticos ou importantes.
O B segue as posições 68–91 do manual vigente. O fórum ACBr registra a
correção, e o escritor fixado em `2784a56` mantém larguras divergentes.
A homologação segue pendente até a aceitação de uma remessa pelo convênio.
