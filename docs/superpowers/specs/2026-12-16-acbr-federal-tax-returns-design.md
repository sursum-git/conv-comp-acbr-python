# Retorno tributário federal base ACBr — desenho

## Intenção

Converter a parte N1/N2/N3 do leitor base CNAB 240 do ACBr para uma API Python
de conferência. O mesmo leitor Delphi é herdado sem sobrescrita por CECRED/Ailos,
Cresol, HSBC, Safra e Inter; a Unicred sobrescreve A/B/G/H, mas mantém N1/N2/N3
no leitor base. A conversão reduz seis lacunas de retorno sem atribuir ao banco
uma homologação que as fontes não provam.

## Escopo

Criar uma engine comum e as funções públicas:

- `parse_cecred_tax_return`
- `parse_cresol_tax_return`
- `parse_hsbc_tax_return`
- `parse_safra_tax_return`
- `parse_unicred_tax_return`
- `parse_inter_tax_return`

Cada função aceitará somente o banco, versão de arquivo e versão de lote que o
escritor ACBr correspondente produz: `085/088/045`, `133/087/012`,
`269/020/020`, `422/103/000`, `136/103/042` e `077/103/000`. Aceitará lotes
`C/22` nas formas `17` (GPS/N1), `16` (DARF/N2) e `18` (DARF Simples/N3).

O resultado comum expõe cabeçalho, lotes, N normalizado por
`read_federal_tax_guide`, ocorrências e os complementos físicos B/W/Z em bruto.
Todos os pagamentos terão `is_settled=False`.

## Fora de escopo

- baixa automática, mesmo com ocorrência `00` ou Z;
- afirmação de retorno aceito, versão de retorno bancária ou homologação;
- N4–N9, A/J/O, DDA e semântica bancária de B/W/Z;
- inferir envelopes diferentes dos escritores ACBr;
- reproduzir o defeito do leitor Delphi que não avança de N para B/W/Z.

## Abordagens consideradas

1. Seis parsers independentes: descartada; repetiria o mesmo N1/N2/N3 herdado.
2. Uma engine com perfis fixos e seis wrappers públicos: escolhida; preserva a
   origem de cada banco, concentra a leitura comum e limita a promessa ao ACBr.
3. Aguardar arquivos reais: continua necessário para produção, mas não impede
   esta conversão de fonte para conferência.

## Decisões técnicas

- O módulo interno será `_acbr_federal_tax_return.py`; os dataclasses terão
  prefixo `AcbrFederalTaxReturn` para tornar a origem explícita.
- O parser verificará 240 posições, banco, header/trailer, numeração física,
  lote `C/22`, forma, versão e quantidade do lote. Não exigirá totais ou
  campos reservados como prova de liquidação.
- B/W/Z ficam associados fisicamente ao N anterior e preservados como dados
  brutos, com sequência e ocorrências. Ordem inválida, complemento órfão ou
  forma N não suportada é erro de leitura.
- A documentação chamará cada rota de "compatibilidade ACBr para conferência".

## Evidência

Na cópia temporária atual do ACBr, `CNAB240.LerTxtRetorno.pas` lê N1, N2 e N3
pelos campos comuns e pelas formas 17, 16 e 18. Os leitores de CECRED, Cresol,
HSBC, Safra e Inter são subclasses vazias desse leitor; o da Unicred não
sobrescreve N. Os escritores confirmam os seis pares de versão de arquivo/lote
listados acima.

## Verificação

- Cada uma das seis APIs lê GPS, DARF e DARF Simples do seu envelope.
- N expõe os campos comuns e específicos corretos; B/W/Z preservam sequência,
  campos brutos e ocorrências.
- Arquivo de outro banco, versão errada, forma fora de 16/17/18, complemento
  sem N, ordem física inválida e trailer com contagem errada são rejeitados.
- Mesmo um N de ocorrência `00` com Z continua sem baixa automática.
