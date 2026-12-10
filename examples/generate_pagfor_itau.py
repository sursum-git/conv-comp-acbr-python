"""Gera uma remessa Itaú de crédito em conta com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, ItauPagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_itau.rem"))
    args = parser.parse_args()
    company = Company(
        name="Comércio Modelo", tax_id="12345678000195",
        bank_account=BankAccount("341", "1234", " ", "12345", "6"), agreement_code="",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo", tax_id="01234567890", bank_account=BankAccount("341", "4321", " ", "54321", "7"),
    )
    payment = AccountPayment(
        beneficiary=beneficiary, payment_date=date(2026, 12, 18),
        amount=Decimal("123.45"), reference="NF-42", clearing_house_code="000",
    )
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 17, 9, 30), (payment,))
    result = ItauPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
