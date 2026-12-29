# Manutenção estrutural de tributos veiculares Bradesco

Para solicitar cancelamento ou reagendamento de IPVA, DPVAT ou licenciamento já incluído, envie a guia original em `BradescoScheduleInstruction` e informe o Nosso Número devolvido pelo banco. A guia original deve manter `our_number=""`; o número bancário vai na instrução. Use os dois perfis explicitamente:

```python
from datetime import date
from dataclasses import replace
from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction

comando = BradescoScheduleInstruction(guia_original, nosso_numero, "reschedule", date(2027, 1, 4))
resultado = BradescoPagForGenerator().generate(
    replace(remessa, payments=(comando,)),
    tax_profile="febraban_compatibility",
    tax_reschedule_profile="acbr_compatibility",
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

`action="cancel"` usa `999` e exige que a nova data seja omitida; `"reschedule"` usa `519` e exige a nova data. O N5/N6/N7 preserva referência da empresa, dados fiscais e valor; o Nosso Número ocupa 38–57, a data de pagamento 88–95, e o valor original permanece no total do lote. O lote deve conter uma modalidade e somente comandos; bloquear, desbloquear e complementos B de manutenção não são cobertos. A opção também funciona em `generate_batches`. O mesmo Nosso Número não pode se repetir em comandos da mesma modalidade no arquivo; operações em arquivos diferentes não são comparadas.

O [writer CNAB 240 ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L630-L650) grava movimento, Nosso Número e data no cabeçalho de N5–N7. O complemento da fonte Delphi examinada produz 239 posições; a biblioteca mantém 240 conforme o perfil FEBRABAN já implementado. O [manual Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=34) lista as formas, mas não comprova esses eventos para tributos veiculares. A chave de identificação, os totais e a aceitação de cada comando exigem confirmação e homologação com o convênio Bradesco. O retorno continua para conferência, sem baixa automática.

[Testes focados](../tests/test_pagfor_bradesco_vehicle_tax_maintenance.py)
