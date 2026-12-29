# Itaú: remessa com empresas do mesmo grupo

`ItauPagForGenerator.generate_batches` aceita `file_company` para identificar
a matriz ou empresa responsável no cabeçalho do arquivo. Cada
`PaymentRemittance` identifica, em `company`, a empresa e a conta debitadas
no respectivo lote. A matriz informada no arquivo não precisa ter um lote de
pagamento próprio.

```python
from pathlib import Path
from pagfor import ItauPagForGenerator

# matriz é um Company; cada remessa já foi montada com a empresa debitada.
resultado = ItauPagForGenerator().generate_batches(
    (remessa_filial_a, remessa_filial_b),
    file_company=matriz,
)
if resultado.errors:
    raise ValueError(resultado.errors)
if resultado.content is None:
    raise ValueError("A remessa não contém dados")
Path("pagamentos_itau.rem").write_bytes(resultado.content)
```

As remessas precisam compartilhar sequência, data e hora de geração e
ambiente. Cada lote continua sujeito às regras de sua modalidade; lotes Pix
devem ficar em arquivo separado dos demais. Ao omitir `file_company`, a
biblioteca mantém a exigência anterior de uma mesma empresa nos lotes.

Nas empresas do arquivo e dos lotes, `account_type` aceita `None` ou `"01"`;
outros tipos e o número específico de conta de pagamento são rejeitados para
evitar descarte. A regra não altera as modalidades do favorecido. O SISPAG
também descreve débito em conta investimento com finalidade própria no header
de lote; esses valores de `account_type` não identificam esse produto e esta
validação não comprova sua contratação ou suporte.

A biblioteca não verifica se as empresas pertencem ao mesmo grupo. Confirme
o vínculo, a contratação e a aceitação das modalidades com o Itaú e homologue
o arquivo antes do uso. A especificação do banco distingue a empresa matriz
no header de arquivo da empresa e conta debitadas em cada lote. [Manual
SISPAG, nota 1](https://download.itau.com.br/bankline/SISPAG_CNAB.pdf#page=45)
