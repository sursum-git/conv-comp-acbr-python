# Nome da remessa de folha Sicredi

O [manual de folha Sicredi, seção 5.3](https://developers.sicredi.com.br/public/docs/getting-started-cnabs-240-payroll), pede o nome `CCCDDMSS.REM`: código do convênio de três a sete dígitos, dia, código do mês e sequência diária. Janeiro a setembro usam `1` a `9`; outubro, novembro e dezembro usam `O`, `N` e `D`.

```python
from datetime import date
from pagfor import sicredi_payroll_filename

nome = sicredi_payroll_filename("0012345", date(2026, 12, 5), daily_sequence=0)
assert nome == "001234505D00.REM"
```

O código é preservado com os zeros à esquerda. O utilitário aceita letras e números ASCII para acompanhar o campo alfanumérico do header, mas o manual ilustra o nome com dígitos; confirme o uso de letras com a cooperativa. A aplicação controla a sequência diária, que começa em `00`, e não deve confundi-la com o NSA registrado no header CNAB. Use a mesma data de geração do arquivo. O utilitário apenas gera o nome: o conteúdo, a sequência e o convênio precisam de homologação com a cooperativa.
