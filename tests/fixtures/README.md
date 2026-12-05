# Amostra de EFD ICMS/IPI

[efd_021_full.txt](efd_021_full.txt) contém uma competência sintética de janeiro de 2027. A NF-e de entrada tem R$ 50 de mercadorias, R$ 9 de ICMS e R$ 5 de IPI. A de saída tem R$ 100 de mercadorias, R$ 18 de ICMS e R$ 10 de IPI. O inventário próprio soma R$ 50. A apuração fecha com R$ 9 de ICMS a recolher e R$ 5 de saldo devedor de IPI.

Os dados de origem estão na função `full_input` de [conftest.py](../conftest.py). O teste de integração compara os bytes com o TXT e verifica o SHA-256, as 86 linhas, os totais finais e as quantidades de cada registro. O cenário sem movimento verifica a codificação ISO-8859-1 também com texto acentuado.

## Gerar no ERP

Com o pacote instalado e os dados convertidos para `EfdInput`, salve `content` como bytes para preservar as quebras CRLF.

```python
from pathlib import Path
from efd_fiscal import EfdFiscalGenerator

resultado = EfdFiscalGenerator().generate(dados)
if resultado.errors:
    for erro in resultado.errors:
        print(erro.code, erro.record, erro.field, erro.reference, erro.message)
else:
    Path("efd.txt").write_bytes(resultado.content)
    print(resultado.sha256)
```

`FiscalItem.total` é o valor da mercadoria. Na composição suportada, os valores de operação incluem o IPI e a ST informados à parte. Em `FiscalDocument`, informe as parcelas de IBS, CBS e IS que compõem o total da nota nos campos `ibs_in_total`, `cbs_in_total` e `selective_tax_in_total`. Essas parcelas integram o C100 e ficam excluídas do C190. A data de entrada ou saída pode ser passada em `entry_exit_date`.

Os documentos devem estar normalizados sob o enfoque do declarante. Operações que exigem o fator de conversão 0220 recebem diagnóstico quando a unidade comercial do C170 difere da unidade de inventário. Itens de uso e consumo (tipo 07) podem informar unidades distintas. Informe a classificação do industrial para o 0002. A conta contábil do H010 deve existir em `accounts` nos perfis A/B.

Informe em `additional_required_records` as obrigações adicionais identificadas pelo ERP ou pela contabilidade, por exemplo produção, CIAP ou informações específicas da UF. A lista vazia declara que não há tais operações. Neste recorte isso corresponde aos envelopes sem movimento de B/D/G/K e às respostas negativas do 1010. Obrigações declaradas fora do recorte bloqueiam a geração. O mesmo ocorre com apuração E200/E300 e inventários diferentes de estoque próprio do fim do período, motivo 01.

## Conferência no PVA

Em 05/12/2026 a validação no PVA EFD ICMS/IPI 6.2.0 estava pendente. A instalação SPED localizada nesta máquina é a da ECD. Ainda não há relatório de erros e advertências do PVA para esta amostra.

Para a conferência, importe uma cópia do arquivo em uma base de testes do [PVA da Receita Federal](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/download/sped/efdi), valide e registre versão, data, erros e advertências. Confira os valores acima nos relatórios de apuração e inventário. O teste termina antes da assinatura e transmissão.
