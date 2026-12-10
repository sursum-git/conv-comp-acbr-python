"""Gera uma remessa Multipag Bradesco com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    BradescoPagForGenerator,
    Company,
    PaymentRemittance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "saida",
        nargs="?",
        type=Path,
        default=Path("pagamentos_bradesco.rem"),
        help="caminho da remessa (padrão: pagamentos_bradesco.rem)",
    )
    args = parser.parse_args()

    company = Company(
        name="Comércio Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount(
            bank_code="237",
            branch_number="1234",
            branch_digit="5",
            account_number="123456",
            account_digit="7",
        ),
        agreement_code="CONVENIO123",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo",
        tax_id="01234567890",
        bank_account=BankAccount(
            bank_code="237",
            branch_number="9876",
            branch_digit="5",
            account_number="654321",
            account_digit="4",
        ),
    )
    payment = AccountPayment(
        beneficiary=beneficiary,
        payment_date=date(2026, 12, 18),
        amount=Decimal("123.45"),
        reference="NF-001",
        clearing_house_code="000",
    )
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2026, 12, 17, 9, 30),
        payments=(payment,),
        test_mode=False,
    )

    result = BradescoPagForGenerator().generate(remittance)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa Bradesco.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa Bradesco retornou sem conteúdo.")
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
