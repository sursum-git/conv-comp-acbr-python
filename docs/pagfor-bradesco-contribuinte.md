# Bradesco: identificação alternativa em tributos federais

O campo N003 do [manual Multipag Bradesco de 240 posições](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=102) prevê identificações alternativas nos segmentos N1 (GPS), N2 (DARF) e N3 (DARF Simples). Os tipos aceitos são `NIT_PIS_PASEP`, `CEI`, `NB`, `TITLE`, `DEBCAD` e `REFERENCE`.

Para GPS, informe `contributor_type` e `contributor_id` diretamente em `GpsPayment`. Para DARF normal ou Simples, use o adaptador existente, sem preencher o CPF/CNPJ no pagamento interno:

```python
from dataclasses import replace
from pagfor import BradescoPagForGenerator, DarfContributorPayment

# `darf` é uma DarfPayment ou DarfSimplesPayment já preenchida.
# `remessa` é uma PaymentRemittance para o Bradesco.
guia = DarfContributorPayment(
    payment=replace(darf, taxpayer_tax_id=""),
    contributor_type="CEI",
    contributor_id="123456789",
)
resultado = BradescoPagForGenerator().generate(replace(remessa, payments=(guia,)))
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

A identificação deve ter de 1 a 14 dígitos e ser diferente de zero. Ela é preenchida com zeros à esquerda, sem validação de dígito verificador para esses tipos. O preenchimento simultâneo de `taxpayer_tax_id` é rejeitado para evitar descartar uma identificação informada.

A inclusão aceita lotes com guias do mesmo tipo com CPF/CNPJ ou identificação alternativa. Também suporta os complementos tributários B e 5, multilote e cancelamento por `BradescoScheduleInstruction` com o Nosso Número. Como nas demais guias N, a manutenção aceita apenas cancelamento.

O adaptador `AcbrInformativeWGenerator` também aceita a identificação alternativa para inclusão de W informativo, respeitando as restrições existentes de combinação com outros complementos.

O retorno preserva tipo e número da identificação alternativa, mas não marca automaticamente a guia como liquidada; a conciliação exige conferência. Os arquivos e retornos devem ser homologados com o Bradesco antes de uso real.
