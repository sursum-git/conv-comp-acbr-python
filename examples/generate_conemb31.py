"""Gera um CONEMB 3.1 PROCEDA em ``conemb31.txt`` no diretório atual."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from edi_proceda import (
    Conemb31,
    Conemb31Carrier,
    Conemb31Complement,
    Conemb31Document,
    Conemb31Generator,
    Conemb31Header,
    Conemb31Invoice,
    Conemb31Knowledge,
    Conemb31Values,
)


document = Conemb31(
    header=Conemb31Header(
        sender="EMBARCADORA EXEMPLO LTDA",
        recipient="TRANSPORTADORA EXEMPLO LTDA",
        generated_at=datetime(2026, 12, 24, 9, 5),
        sequence=1,
    ),
    documents=(
        Conemb31Document(
            document_id="CONEMB-EXEMPLO",
            carrier=Conemb31Carrier(
                tax_id="12.345.678/0001-90",
                legal_name="TRANSPORTADORA EXEMPLO LTDA",
            ),
            knowledges=(
                Conemb31Knowledge(
                    branch="MATRIZ",
                    series="1",
                    number="12345",
                    issued_on=date(2026, 12, 23),
                    freight_condition="C",
                    values=Conemb31Values(
                        transported_weight=Decimal("100.00"),
                        total_freight=Decimal("123.45"),
                    ),
                    tax_substitution="2",
                    issuer_tax_id="11.222.333/0001-44",
                    shipper_tax_id="55.666.777/0001-88",
                    invoices=(Conemb31Invoice(series="1", number="123"),),
                    cfop="5353",
                    complement=Conemb31Complement(
                        transport_mode="BR01",
                        collection_request="COLETA-1",
                    ),
                ),
            ),
            total_amount=Decimal("123.45"),
        ),
    ),
)

result = Conemb31Generator().generate(document)
if result.errors:
    raise RuntimeError("; ".join(error.message for error in result.errors))

assert result.content is not None
Path("conemb31.txt").write_bytes(result.content)
print("Arquivo CONEMB 3.1 criado: conemb31.txt")
