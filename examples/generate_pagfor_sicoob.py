"""Gera uma remessa Sicoob de crédito em conta com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, SicoobPagForGenerator


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_sicoob.rem"))
    args = parser.parse_args()
    company = Company(
        "Comércio Modelo", "12345678000195", BankAccount("756", "1234", "5", "123456", "7"),
        agreement_code="3984",
    )
    beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("756", "9876", "1", "456", "4"))
    payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "NF-100", "000")
    remittance = PaymentRemittance(
        company, sequence=11, generated_at=datetime(2026, 12, 17, 9, 30), payments=(payment,),
    )
    result = SicoobPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
