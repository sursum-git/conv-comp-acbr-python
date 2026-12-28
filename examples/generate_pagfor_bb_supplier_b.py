"""Gera um B rico BB de compatibilidade ACBr com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount,
    Beneficiary, Company, PagForGenerator, PaymentRemittance, PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, nargs="?", default=Path("bb_segmento_b.rem"))
    args = parser.parse_args()
    company = Company("Empresa Modelo", "12345678000195", BankAccount("001", "1234", "5", "123456", "7"), "123456789")
    beneficiary = Beneficiary("Fornecedor Modelo", "01234567890", BankAccount("237", "1234", "5", "987654", "3"))
    payment = AccountPayment(beneficiary, date(2027, 1, 15), Decimal("125.00"), "NF-42", "018", "TED", "00010")
    address = PostalAddress("Rua Exemplo", "42", "Sao Paulo", "01001000", "SP")
    segment = AcbrSupplierSegmentB(beneficiary.tax_id, address, due_date=date(2027, 1, 15),
                                   amount=Decimal("125.00"), document_code="NF-42")
    remittance = PaymentRemittance(company, 1, datetime(2027, 1, 14, 9, 30),
                                   (AcbrSupplierSegmentBPayment(payment, (segment,)),), test_mode=True)
    result = PagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
