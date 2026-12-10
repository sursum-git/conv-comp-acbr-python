"""Gera uma remessa de crédito em conta Safra com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, SafraPagForGenerator


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_safra.rem"))
    args = parser.parse_args()
    origin = BankAccount("422", "123", " ", "45678", "2", account_type="01")
    company = Company("Empresa Exemplo", "12345678000195", origin, "CONV-01")
    supplier = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("422", "12", "9", "9876", "3"))
    payment = AccountPayment(supplier, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = SafraPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
