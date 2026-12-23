# EDI PROCEDA — CONEMB 3.1

O pacote `edi_proceda` converte o núcleo do `ACBrEDIConhectos` para Python, sem dependência de Odoo. O primeiro leiaute é o CONEMB 3.1: registros de 680 posições, codificação ISO-8859-1 e quebra CRLF.

## Entrada da aplicação

A biblioteca recebe o documento fiscal já estruturado; ela não consulta banco, Odoo, CT-e ou NF-e por conta própria. O adaptador da aplicação deve montar a hierarquia abaixo à medida que coleta os documentos e chamar o gerador ao fechar o intercâmbio:

```text
Conemb31 (arquivo)
  Conemb31Header
  Conemb31Document (grupo CONEMB)
    Conemb31Carrier
    Conemb31Knowledge (um conhecimento)
      Conemb31Invoice (até 40 notas)
      Conemb31Complement (opcional)
```

O total do registro `323` é informado em `Conemb31Document.total_amount`. Ele não é deduzido automaticamente do frete, porque o fonte ACBr recebe esse total pronto e o leiaute não fixa sua regra de composição.

Cada `322` exige ao menos uma nota e um `cfop`. Os identificadores do emissor, embarcadora e transportadora neste primeiro perfil são CNPJ de 14 dígitos; a biblioteca valida formato e largura, não os dígitos verificadores.

```python
from datetime import date, datetime
from decimal import Decimal

from edi_proceda import (
    Conemb31,
    Conemb31Carrier,
    Conemb31Document,
    Conemb31Generator,
    Conemb31Header,
    Conemb31Invoice,
    Conemb31Knowledge,
    Conemb31Values,
)

document = Conemb31(
    header=Conemb31Header("EMBARCADORA LTDA", "TRANSPORTADORA LTDA", datetime.now(), 1),
    documents=(
        Conemb31Document(
            carrier=Conemb31Carrier("12345678000190", "TRANSPORTADORA LTDA"),
            knowledges=(
                Conemb31Knowledge(
                    branch="MATRIZ",
                    series="1",
                    number="12345",
                    issued_on=date(2026, 12, 24),
                    freight_condition="C",
                    values=Conemb31Values(total_freight=Decimal("123.45")),
                    tax_substitution="2",
                    issuer_tax_id="11222333000144",
                    shipper_tax_id="55666777000188",
                    invoices=(Conemb31Invoice("1", "123"),),
                    cfop="5353",
                ),
            ),
            total_amount=Decimal("123.45"),
        ),
    ),
)

result = Conemb31Generator().generate(document)
if result.errors:
    raise ValueError(result.errors)

arquivo = result.content
```

`generate()` é atômico: se um campo não couber, houver CNPJ fora do formato de 14 dígitos ou o conhecimento tiver mais de 40 notas, devolve `content=None` e diagnósticos em `errors`. Não retorna arquivo parcial. A biblioteca não calcula os dígitos verificadores do CNPJ.

O exemplo completo está em [generate_conemb31.py](../examples/generate_conemb31.py).

## Registros e leitura

O perfil base segue esta ordem por documento:

```text
000
  320
    321
      322
      [329]
    323
```

Há vários grupos `320` por arquivo. O leitor valida tamanho, ordem, números, campos reservados e quantidade do `323`:

```python
from edi_proceda import parse_conemb31

model = parse_conemb31(arquivo)
```

Erros de leitura levantam `EdiParseError` com linha, registro e campo. O arquivo lido pode ser gerado novamente sem alterar bytes quando usa o mesmo perfil.

## Perfis do registro 329

`proceda_31` é o padrão e é o perfil recomendado. No `329`, ele usa somente os campos base até a posição 120; as posições 121–680 são reservadas e devem ficar em branco.

`acbr_ve31_329` é uma compatibilidade explícita com o gravador Delphi atual do ACBr. Ele adiciona `access_key` (44 posições) e `document_type` (duas posições semânticas mais uma posição em branco para completar 680). Use-o somente quando a transportadora homologar essa variante:

```python
document = Conemb31(..., profile="acbr_ve31_329")
model = parse_conemb31(arquivo, profile="acbr_ve31_329")
```

O perfil estrito rejeita dados dessa extensão; isso impede perder chave de acesso silenciosamente. O leitor Delphi do ACBr e o RTF distribuído pelo projeto divergem na largura final do `329`, por isso nenhum perfil é selecionado automaticamente.

No perfil estrito, a substituição tributária aceita `1` (sim) ou `2` (não), como o leiaute PROCEDA. O perfil de compatibilidade ACBr também aceita `3` (isento), reproduzindo o enum Delphi. O meio de transporte do `329` é condicional: quando informado, deve ser um dos códigos do ACBr (`BR01`, `C20` e outros do leiaute); quando omitido, permanece em branco.

## Limites atuais

- CONEMB 3.1 apenas; 3.0, 3.0a, 5.0 e a extensão CT-e posterior são escopos separados.
- No máximo 40 notas em cada `322`. A continuação em múltiplos conhecimentos requer regra homologada do parceiro e não é particionada automaticamente.
- Quando `document_id` estiver vazio, o primeiro `320` usa a sequência do cabeçalho e os demais avançam essa sequência para evitar identificadores duplicados. Informe IDs explícitos quando o parceiro tiver regra própria.
- A aceitação operacional depende da transportadora, do contrato EDI e de uma amostra homologada. Os testes locais validam estrutura e posições, não substituem a homologação.

## Referências

- [Fonte `ACBrEDIConhectos.pas`](https://github.com/frones/ACBr/blob/master/Fontes/ACBrTXT/ACBrEDI/ACBrEDIConhectos.pas)
- [Conversores do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrTXT/ACBrEDI/pediConversao.pas)
- [Leiaute CONEMB 3.1 distribuído pelo ACBr](https://svn.code.sf.net/p/acbr/code/tools/Arquivos%20EDI/LayOutProcedaCONEMB31.rtf)
- [Leiaute PROCEDA CONEMB 3.1](https://tecnologia.bbmlogistica.com.br/assets/files/conemb-3.1-95f798f75f60ae29029ac10d87305c74.pdf)
