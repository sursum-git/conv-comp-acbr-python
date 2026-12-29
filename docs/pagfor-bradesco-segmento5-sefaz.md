# Dados SEFAZ-SP no segmento 5 Bradesco

Para informar a cauda tributária do segmento 5 de uma guia GARE-SP, use o campo opcional `tax_data`:

```python
from dataclasses import replace
from pagfor import (
    BradescoPagForGenerator, BradescoSegment5, BradescoSegment5Payment,
    BradescoTaxSegment5Data,
)

dados = BradescoTaxSegment5Data(
    version="001", effective_time="142536", revenue_code="0462",
    municipality_code="12", license_plate="ABC1D23", aiim_number="123",
    active_debt="456", exercise="2026", single_installment="COTA-1",
)
pagamento = BradescoSegment5Payment(guia_gare, BradescoSegment5(tax_data=dados))
resultado = BradescoPagForGenerator().generate(replace(remessa, payments=(pagamento,)))
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

O registro 5 mantém os campos comuns e grava versão em 136–138, horário em 139–144, receita em 145–150, município em 151–154, placa em 155–161, AIIM em 162–170, dívida ativa em 171–183, exercício em 184–187 e cota em 188–197. Ao informar `tax_data`, inclua ao menos um campo; no padrão `serialization="bank_numeric"`, AIIM e dívida ativa são numéricos e completados com zeros, conforme o manual; os demais campos numéricos omitidos também recebem zeros. O horário deve ter seis dígitos `HHMMSS`. Sem `tax_data`, a cauda mantém os bytes anteriores, com espaços.

Para reproduzir o writer ACBr, use `serialization="acbr_compatibility"` em `BradescoTaxSegment5Data`: AIIM e dívida ativa passam a ser texto alinhado à esquerda, inclusive com espaços quando omitidos, e a placa conserva o texto informado. A opção também é aceita em GPS, DARF, DARF Simples, IPVA, DPVAT e licenciamento. Para as três guias veiculares, adicione `tax_profile="febraban_compatibility"` ao gerador; cada guia pode ter o segmento 5 ou B, sem combiná-los. A opção preserva os dados da guia, os sequenciais e a soma financeira; manutenção com segmento 5 continua indisponível.

O [writer Bradesco do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Bradesco.GravarTxtRemessa.pas#L288-L357) usa campos textuais (`tcStr`) para AIIM e dívida ativa, enquanto o [manual Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=41) os classifica como numéricos e associa a cauda ao comprovante SEFAZ-SP. A fonte não confirma aceite desses campos na remessa ou nas demais guias: confirme e homologue cada combinação com o convênio antes de uso em produção.

[Testes focados](../tests/test_pagfor_bradesco_segment5_sefaz.py)
