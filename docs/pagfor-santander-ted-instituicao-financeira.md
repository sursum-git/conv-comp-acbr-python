# Santander: TED para instituição financeira

Use `SantanderFinancialInstitutionTedPayment(payment)` quando o próprio beneficiário da TED for uma instituição financeira. Informe no `AccountPayment` a modalidade `TED`, câmara `810`, finalidade de cinco dígitos e um `Beneficiary` com nome, CPF/CNPJ e `BankAccount` de banco externo. A agência e a conta podem ser omitidas juntas; quando informadas, devem ser completas e não zeradas.

```python
from dataclasses import replace
from pagfor import BankAccount, Beneficiary, SantanderFinancialInstitutionTedPayment, SantanderPagForGenerator

# remessa e pagamento são objetos já preenchidos pela aplicação.
instituicao = Beneficiary("Instituicao Financeira", "12345678000195", BankAccount("001", "", "", "", ""))
ted = replace(pagamento, beneficiary=instituicao, transfer_method="TED",
              clearing_house_code="810", transfer_code="00010")
resultado = SantanderPagForGenerator().generate(
    replace(remessa, payments=(SantanderFinancialInstitutionTedPayment(ted),))
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

O segmento A usa a forma `03`; o B registra `S` na posição 232, conforme G029. Os dois registros contam nos trailers, enquanto o valor é somado uma vez. Pagamentos normais e TED para instituição financeira podem compartilhar o lote quando têm modalidade compatível. A manutenção desta variante ainda não é oferecida. O retorno expõe `beneficiary_indicator` no pagamento para forma `03`, preserva os segmentos B brutos e mantém `is_settled=False` para o indicador `S`.

O [manual Santander v11.7, notas G003, G014 e G029–G030](https://cms.santander.com.br/sites/WPS/documentos/arq-layout-pagamento-fornecedores-set24/26-05-25_132828_pagamento-fornecedores-layout-cnab-240.pdf#page=44) determina câmara `810` quando o favorecido é uma instituição financeira; para banco sem COMPE, G030 descreve `888` e ISPB. Essa combinação precisa de confirmação, portanto a API aceita somente COMPE externo com `810` e rejeita ISPB nesse perfil. O aceite da modalidade e a confirmação do retorno dependem de homologação no convênio.
