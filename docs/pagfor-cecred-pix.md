# Pix por arquivo Ailos (085)

O perfil `ailos_103` gera remessas CNAB 240 exclusivas de transferências Pix. O arquivo usa versão 046, lotes C/20/45/103 e segmentos A e B. A API anterior mantém seu comportamento quando o perfil não é informado.

```python
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Beneficiary, CecredPagForGenerator, Company, PaymentRemittance, PixTransferPayment

empresa = Company("Empresa", "12345678000195", BankAccount("085", "1234", "0", "547", "6"), "A-42")
conta = BankAccount("001", "1234", " ", "9876", "1")
favorecido = Beneficiary("Recebedor", "01234567890", conta)
pagamento = PixTransferPayment(favorecido, date(2026, 12, 15), Decimal("19.95"), "REF-PIX", "nome@example.com", pix_txid="TX123")
remessa = PaymentRemittance(empresa, 78, datetime(2026, 12, 10, 9, 5, 3), (pagamento,))
resultado = CecredPagForGenerator().generate(remessa, pix_profile="ailos_103")
if resultado.errors:
    raise ValueError(resultado.errors)
Path("remessa.txt").write_bytes(resultado.content)
```

Para vários lotes Pix com o mesmo cabeçalho de arquivo, use `CecredPagForGenerator().generate_pix_batches((remessa1, remessa2))`; cada remessa representa um lote. Cada pagamento exige os dados bancários do favorecido. São reconhecidas chaves de telefone, e-mail, CPF/CNPJ e aleatória; para dados bancários use chave `None` e `account_type` da conta do favorecido (`"01"`, `"02"` ou `"03"`). O dígito da agência do favorecido deve estar vazio. QR Code e copia e cola não estão descritos no leiaute utilizado. Mensagem, ISPB e tipo de conta para transferência por chave são rejeitados, pois não há posição inequívoca na tabela. O código de convênio pode constar no cabeçalho do arquivo; o do lote fica em branco.

O retorno é lido separadamente para conferência:

```python
from pagfor import parse_cecred_pix_return

retorno = parse_cecred_pix_return(Path("retorno.txt").read_bytes())
for lote in retorno.batches:
    for item in lote.payments:
        print(item.payer_reference, item.occurrences, item.z_occurrences, item.is_settled)
```

O código `BD` indica inclusão/agendamento no retorno de conciliação, não pagamento efetuado. O consolidado pode reunir movimentos de remessas diferentes e acrescentar segmento Z. Nenhuma ocorrência neste leitor produz baixa automática: `is_settled` permanece falso. Os segmentos originais são preservados em `raw_a`, `raw_b` e `raw_z`. A cópia consultada diverge entre comprimentos e posições do Z; `authentication` e `authentication_protocol` usam as posições explícitas 15–47 e 48–103, e o registro integral permite conferência.

## Limites da especificação e homologação

O serviço é confirmado pela [Ailos](https://www.ailos.coop.br/para-seu-negocio/pagamentos-e-recebimentos) e pelo [guia Omie](https://ajuda.omie.com.br/pt-BR/articles/12258515-pagamentos-via-cnab-com-o-banco-ailos-085). As posições foram obtidas de uma [cópia não oficial do manual técnico versão 1.0](https://pt.scribd.com/document/1101435369/Manual-T-cnico-Pix-Transfer-ncia-por-Arquivo-v1), identificada como interna e restrita, e não de um manual fornecido pela cooperativa. A tabela reserva A.178–217 como brancos, embora a nota G031 descreva campos nessa região; também não detalha expressamente o conteúdo da informação 12 para a modalidade CPF/CNPJ. Nesta implementação, o documento vai no campo de inscrição e a informação 12 fica em branco para essa modalidade. A data de lançamento segue a tabela específica, que a iguala à data de pagamento.

Confirme essas decisões e obtenha o manual autorizado e a homologação da cooperativa antes do uso real. Os testes locais não comprovam aceitação nem liquidação bancária.
