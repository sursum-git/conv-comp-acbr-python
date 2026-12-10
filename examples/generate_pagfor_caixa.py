"""Gera uma remessa Caixa de crédito em conta com dados fictícios de teste."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, CaixaPagForConfig, CaixaPagForGenerator, Company, PaymentRemittance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_caixa.rem"))
    args = parser.parse_args()

    company = Company(
        name="Comércio Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount("104", "1234", "5", "000300000133", "7"),
        agreement_code="123456010007",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo",
        tax_id="01234567890",
        bank_account=BankAccount("104", "9876", "5", "000100000456", "4"),
    )
    payment = AccountPayment(
        beneficiary=beneficiary,
        payment_date=date(2026, 12, 18),
        amount=Decimal("123.45"),
        reference="1",
        clearing_house_code="000",
    )
    remittance = PaymentRemittance(
        company=company, sequence=1, generated_at=datetime(2026, 12, 17, 9, 30),
        payments=(payment,), test_mode=True,
    )
    config = CaixaPagForConfig(transmission_parameter="07", environment="T")
    result = CaixaPagForGenerator(config).generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
