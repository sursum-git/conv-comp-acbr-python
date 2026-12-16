# Retorno de conta base ACBr — desenho

## Intenção

Converter o caminho A/B/C/D/5/Z de retorno CNAB-240 herdado de
`TArquivoR_CNAB240` para CECRED/Ailos, Cresol e Safra. A API serve somente
para conferência posicional do comportamento atual do ACBr; não declara
contrato bancário, homologação, conciliação produtiva ou baixa automática.

## Escopo

Expor três funções públicas que recebem `content: bytes` e retornam uma
estrutura comum:

- `parse_cecred_account_return`
- `parse_cresol_account_return`
- `parse_safra_account_return`

Cada wrapper aceita exclusivamente retorno CNAB-240 tipo `2`, nos perfis
herdados e nas formas de fornecedor que os escritores do projeto emitem:

| Banco | Arquivo | Lote aceito |
| --- | --- | --- |
| CECRED/Ailos | `085/088` | `C/20/01`, `C/20/03`, `C/20/41`, versão `045` |
| Cresol | `133/087` | `C/20/01`, `C/20/03`, `C/20/41`, versão `045` |
| Safra | `422/103` | `C/20/01`, `C/20/03`, versão `000` |

Um grupo físico abre em A. Após A, B, C, D, 5 e Z podem aparecer em ordem
física e repetir; cada linha preserva sequência, ocorrências e conteúdo
bruto. B convencional ganha campos posicionais; B com código de iniciação
Pix continua disponível somente como complemento bruto, como no leitor-base.
C expõe retenções e conta substituta; Z expõe autenticação e referência. D e
5 não recebem semântica porque o leitor-base não as decodifica.

O parser valida 240 posições, banco, retorno tipo `2`, versão de arquivo e
lote, serviço/forma, sequenciais físicos e contagens de lote/arquivo. Aceita
um Ctrl-Z terminal. Cada pagamento tem `is_settled=False`, sem argumento
`production`.

## Mapeamento posicional

O A comum usa movimento 15–17, câmara 18–20, conta do favorecido 21–43,
nome 44–63, Seu Número 74–93, data prevista 94–101, moeda/quantidade
102–119, valor previsto 120–134, Nosso Número 135–154, data/valor efetivos
155–177, informação adicional 178–217, código DOC 218–219, reserva crua
220–230 e ocorrências 231–240.

O B convencional lê inscrição 18–32, endereço 33–127, vencimento 128–135,
valores 136–210 e documento 211–225. O C lê IR/ISS/IOF/deduções/acréscimos
18–92, conta substituta 93–112 e INSS 113–127. O Z lê autenticação 15–78,
referência 79–103 e ocorrências 231–240. Todas as posições não interpretadas
continuam acessíveis em campos `raw_*`.

## Fora de escopo

- HSBC legado, cujos campos A/Z divergem do layout-base;
- Unicred Cooperativa, que sobrescreve A/B e não lê Z;
- Pix, DDA, manutenção, liquidação ou baixa automática;
- confirmação de que qualquer convênio bancário emite estes envelopes;
- interpretações de D e 5 além da preservação física.

## Evidência

`CNAB240.LerTxtRetorno.pas` lê A, B, C e Z na base; CECRED, Cresol e Safra
herdam `TArquivoR_CNAB240` sem sobrescrita. Os escritores e adaptadores
Python comprovam os três envelopes de remessa usados como filtros estritos.
Essa evidência permite a conversão de compatibilidade, não a declaração de
aceite do retorno por cada banco.

## Verificação

- Os três wrappers aceitam somente seus envelopes e formas.
- A, B, C e Z expõem os campos posicionais; D/5 e B Pix ficam preservados
  sem semântica inventada.
- Complementos repetidos e em ordem física não canônica pertencem ao A
  imediatamente anterior.
- Arquivo/lote errado, complemento órfão, sequência inválida ou contagem
  divergente falham.
- Ctrl-Z, ocorrência `00` e Z não tornam nenhum pagamento liquidado.
