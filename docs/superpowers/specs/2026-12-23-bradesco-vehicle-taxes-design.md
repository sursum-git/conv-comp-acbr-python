# PagFor — tributos veiculares Bradesco N5--N7

## Intenção

Converter para Python a remessa e a leitura estrutural dos tributos
veiculares que o Multipag Bradesco identifica pelas formas `25` (IPVA),
`27` (DPVAT) e `26` (licenciamento). A rota é explícita porque o escritor
Delphi atual produz 239 posições nesses complementos, enquanto CNAB exige
240.

## Escopo

`BradescoPagForGenerator.generate()` e `generate_batches()` receberão
`tax_profile="febraban_compatibility"`. Com esse perfil, cada remessa aceita
somente uma classe homogênea entre `IpvaPayment`, `DpvatPayment` e
`LicensingPayment` e gera:

| Guia | Forma | Complemento | Envelope do lote |
| --- | --- | --- | --- |
| IPVA | `25` | N5 | `237/089/C/22/25/012` |
| DPVAT | `27` | N6 | `237/089/C/22/27/012` |
| Licenciamento | `26` | N7 | `237/089/C/22/26/012` |

O indicador de débito do lote é `01`. O detalhe N terá exatamente 240
caracteres e reutilizará o serializador compartilhado de N5--N7. A chamada
normal, sem o perfil, continuará rejeitando essas guias para não mudar a API
ou prometer aceite contratual implícito.

`parse_bradesco_tax_return()` aceitará as mesmas formas somente para
conferência: o objeto de guia terá os campos veiculares tipados e
`is_settled` será sempre `False` para N5--N7, mesmo em produção e com Z
válido. B, W, 5 e Z recebidos continuam nos campos brutos existentes.

O exemplo Bradesco ganhará as opções `--ipva`, `--dpvat` e
`--licenciamento`; cada uma ativa o perfil explicitamente e grava uma guia
fictícia de sua forma.

## Mapeamento N5--N7

As posições abaixo são CNAB, começando em 1:

| Campo | N5/IPVA e N6/DPVAT | N7/licenciamento |
| --- | --- | --- |
| Receita, tipo e documento | 111--132 | 111--132 |
| Forma | `25` ou `27`, 133--134 | `26`, 133--134 |
| Exercício | 135--138 | 135--138 |
| RENAVAM original | 139--147 | 139--147 |
| UF, município, placa | 148--161 | 148--161 |
| Opção de pagamento | 162; IPVA `1`--`8`, DPVAT `5` | 162, fixo `5` |
| Retirada CRLV | em branco | 163, `1` ou `2` |
| Novo RENAVAM | 163--174 | 164--175 |
| Reserva | 175--230 | 176--230 |

As ocorrências ocupam 231--240. O valor financeiro continua no N comum,
96--110, e só ele entra no trailer.

## Decisões

- O valor do perfil é `febraban_compatibility`, não
  `acbr_compatibility`: ele corrige explicitamente o defeito físico do writer
  Delphi usando o padrão FEBRABAN, sem alegar que a variante defeituosa do
  ACBr foi aceita pelo banco.
- O perfil não pode ser combinado com `darj_profile`, DDA, segmento B
  tributário, manutenção ou outros tipos de pagamento.
- A inclusão exige Nosso Número vazio, referência da empresa identificável,
  receita diferente de zero e CPF/CNPJ válido; mantém as salvaguardas já
  usadas nos N1--N4 Bradesco.
- O leitor reutiliza `read_acbr_vehicle_tax_guide`; não duplica offsets.
- N5--N7 nunca entram na regra de baixa automática até haver retorno real
  homologado do convênio.

## Fora de escopo

- Aceite/homologação do convênio Multipag, transmissão ao banco e API Pix.
- Segmentos B, W, 5 adicionais na remessa N5--N7.
- Exclusão, bloqueio, desbloqueio, reagendamento ou alteração de valor.
- Consulta de valores de veículo e interpretação de regras estaduais.

## Evidência

- O [manual Multipag Bradesco](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=34)
  lista as formas 25, 26 e 27 em `C/22` e a versão de lote `012`.
- O [CNAB 240 FEBRABAN 10.11](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf#page=41)
  fixa os campos posicionais de N5, N6 e N7.
- `src/pagfor/_cnab240_acbr_vehicle_tax.py` já compõe as 240 posições
  corretas; a lacuna é conectá-lo ao envelope Bradesco e ao leitor local.

## Verificação

- Testes posicionais independentes conferem as três formas, cada offset e o
  total/trailer do lote.
- Lotes mistos, perfil inválido, Nosso Número preenchido, CPF/CNPJ inválido,
  receita zerada, DDA e combinação com DARJ falham antes de gerar conteúdo.
- `generate_batches()` preserva cada forma em seu lote e não mistura perfis.
- Retornos N5--N7 preservam o veículo e complementos físicos, mas nunca
  sinalizam baixa automática.
