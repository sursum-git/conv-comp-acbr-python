"""Gera uma remessa Unicred Cooperativa de crédito em conta com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, UnicredCooperativaPagForGenerator,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_unicred_cooperativa.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("136", "2143", "0", "5378", "6"), "1")
    beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("136", "4321", "0", "321", "5"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = UnicredCooperativaPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
