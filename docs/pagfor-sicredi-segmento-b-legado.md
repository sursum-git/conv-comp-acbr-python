# Sicredi: segmento B de compatibilidade ACBr

O perfil legado `legacy_082_042` aceita `AcbrSupplierSegmentBPayment` para
informar zero, um ou vários segmentos B associados a um pagamento em conta.
Cada B recebe CPF/CNPJ, endereço, vencimento, valores, código de documento,
aviso ao favorecido, código da unidade gestora e ISPB. Sem o wrapper, a geração
mantém o segmento B convencional já existente.

```python
from datetime import date
from decimal import Decimal
from pagfor import AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, PostalAddress

# `pagamento` é um AccountPayment preparado pelo chamador.
detalhe = AcbrSupplierSegmentB(
    tax_id="01234567890",
    address=PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP"),
    due_date=date(2026, 12, 18),
    amount=Decimal("20.00"),
    document_code="NF-42",
    beneficiary_notice="1",
    government_unit_code=123,
    ispb="01234567",
)
pagamento_com_b = AcbrSupplierSegmentBPayment(pagamento, (detalhe,))
# Passe pagamento_com_b em PaymentRemittance.payments e use
# SicrediPagForGenerator().generate(remessa).
```

`beneficiary_notice` deve ter um dígito; `ispb`, oito dígitos ou `None`
(zeros). Se `AccountPayment.ispb` for preenchido, todos os segmentos B devem
repetir esse valor; a lista vazia é rejeitada nesse caso. Quando nenhum B
contém o CPF/CNPJ do favorecido informado no pagamento, inclusive com lista
vazia, a geração produz `beneficiary_document_not_transmitted` em `warnings`.
O documento então não é transmitido: avalie o aviso antes de enviar a remessa.
É possível combinar com o segmento C usando
`AcbrSupplierSegmentCPayment(pagamento_com_b, (retencao,))`. Os totais somam
os valores dos pagamentos, enquanto a numeração e a contagem consideram cada
registro físico B e C.

O CNPJ alfanumérico do favorecido é aceito nesta opção. Para transmiti-lo,
informe-o em ao menos um segmento B; caso contrário, será emitido o aviso.
A identificação da empresa e o caminho convencional continuam com as regras anteriores.

Essa opção reproduz o escritor Sicredi do ACBr no perfil legado; a aceitação
de cada combinação depende do convênio e deve ser homologada com o banco. O
perfil atual `current_089_045` usa sua própria interface de endereço e documento
e não aceita esse wrapper.

Referência: [escritor Sicredi do ACBr, revisão d0cf914](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicredi.GravarTxtRemessa.pas).
