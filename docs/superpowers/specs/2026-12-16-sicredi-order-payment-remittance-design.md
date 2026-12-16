# Remessa atual de Ordem de Pagamento Sicredi

## Intenção

Permitir a inclusão de Ordem de Pagamento (OP) Sicredi no perfil atual
`748/089/C/20/10/045`, sem mudar a saída histórica `082/042` que já é
produzida pelo adaptador.

## Evidência e estado atual

O guia vigente do Sicredi lista OP como pagamento de fornecedor, serviço `20`,
forma `10`, câmara `000` e segmentos A+B obrigatórios. Ele fixa o arquivo
atual em `089`, a versão PagFor em `045`, limita uma OP a R$ 10.000,00 e um
lote a 10.000 movimentos.

Hoje `SicrediPagForGenerator` aceita `AccountPayment`, mas o caminho comum
só reconhece crédito interno, DOC e TED; portanto não cria forma `10`. O
perfil atual de arrecadação já demonstra como preservar o modo legado por uma
seleção opt-in, mas é O-only e usa `089/012`.

Fontes: [Guia CNAB 240 PagFor Sicredi](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-pagfor), seções 4.3--4.4, 5.1--5.4 e notas G015--G016.

## Desenho escolhido

A API pública ganhará uma seleção independente de conta:

```python
SicrediPagForGenerator().generate(
    remittance,
    account_layout="current_089_045",
)
```

`account_layout="legacy_082_042"` continua o padrão. O perfil atual aceita
somente uma tupla homogênea de `AccountPayment` em que
`transfer_method="OP"`. Ele reutiliza os modelos existentes e a montagem
CNAB-240; nenhum novo tipo de domínio é necessário.

Uma base privada comum aos perfis atuais Sicredi manterá a validação da
empresa e o convênio de até quatro posições. O writer OP sobrescreverá apenas
a seleção e a serialização A/B que divergem do caminho legado: referência de
20 posições, forma `10` e limites próprios. Assim, O atual e todos os writers
legados mantêm seus bytes.

## Contrato do perfil atual

- Header de arquivo: banco `748`, versão `089`, convênio em 33--36 e espaços
  em 37--52.
- Header de lote: `C/20/10/045`; campos 221--240 ficam em branco.
- Cada OP produz A de inclusão `000` e B, com câmara `000`, banco/agência/
  conta do favorecido, nome, referência empresarial em 74--93, data, `BRL`,
  valor em centavos e número bancário em branco. Finalidades DOC/TED ficam em
  branco e o aviso ao favorecido é `0`.
- B recebe CPF/CNPJ do favorecido; os campos opcionais de endereço ficam
  em branco/zero conforme o layout compartilhado e o aviso fica em `0`.
- Trailer do lote totaliza os A+B, usa valor em 24--41 e zeros apenas em
  42--59; o arquivo continua ASCII, registros de 240 posições e CRLF.

O perfil exige câmara `000`, `transfer_code is None`, `ispb is None`, valor
positivo até R$ 10.000,00, referência ASCII imprimível, identificável e
alinhada à esquerda de 1 a 20 posições, favorecido identificado com CPF/CNPJ
e banco/agência/conta não-zerados. Há no máximo 10.000 OPs por lote. Qualquer
erro devolve diagnóstico sem conteúdo parcial.

## Fora de escopo

- Mudar o padrão legado, converter arquivos antigos ou estender outras formas
  de pagamento do perfil `089/045`.
- Cancelamento, manutenção, baixa automática ou parser de retorno OP. O leitor
  atual aceita somente as formas 01 e 41; isso permanece explícito.
- Declarar produção ou homologação sem uma remessa e retorno aceitos pelo
  convênio real.

## Critérios de aceitação

- A opção atual gera A+B e envelope `748/089/C/20/10/045` nas posições
  documentadas, com CRLF e 240 bytes por registro.
- O modo padrão e o opt-in legado continuam byte a byte iguais.
- Câmara, modalidade, campos descartados, referência, limite monetário,
  quantidade e lotes mistos são rejeitados atomicamente.
- README e a matriz de cobertura deixam claro o recorte, a ausência de retorno
  e cancelamento OP, e a necessidade de homologação.
