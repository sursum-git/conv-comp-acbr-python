"""Gera remessa Bradesco com dados fictícios e segmento B no perfil ACBr.

O manual Multipag v6 descreve o endereço de formas divergentes. Homologue o
perfil ACBr (logradouro em 33–62 e número em 63–67) antes de enviar ao banco.
"""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount,
    Beneficiary, BradescoPagForGenerator, Company, PaymentRemittance, PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, nargs="?", default=Path("bradesco_segmento_b.rem"))
    args = parser.parse_args()
    company = Company("Empresa Modelo", "12345678000195", BankAccount("237", "1234", "5", "123456", "7"), "123456789")
    beneficiary = Beneficiary("Fornecedor Modelo", "01234567890", BankAccount("237", "1234", "5", "987654", "3"))
    payment = AccountPayment(beneficiary, date(2027, 1, 15), Decimal("125.00"), "NF-42", "000")
    address = PostalAddress("Rua Exemplo", "42", "Sao Paulo", "01001000", "SP")
    segment = AcbrSupplierSegmentB(beneficiary.tax_id, address, due_date=date(2027, 1, 15),
                                   amount=Decimal("125.00"), document_code="NF-42")
    remittance = PaymentRemittance(company, 1, datetime(2027, 1, 14, 9, 30),
                                   (AcbrSupplierSegmentBPayment(payment, (segment,)),))
    result = BradescoPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
