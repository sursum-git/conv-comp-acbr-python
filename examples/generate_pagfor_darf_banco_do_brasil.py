"""Gera uma remessa de DARF comum do Banco do Brasil com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Company, DarfPayment, PagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "saida",
        nargs="?",
        type=Path,
        default=Path("pagfor_darf_bb.cnab"),
        help="caminho da remessa (padrão: pagfor_darf_bb.cnab)",
    )
    args = parser.parse_args()

    company = Company(
        name="Indústria Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount(
            bank_code="001",
            branch_number="1234",
            branch_digit="5",
            account_number="123456",
            account_digit="7",
        ),
        agreement_code="123456789",
    )
    payment = DarfPayment(
        revenue_code="0561",
        taxpayer_tax_id=company.tax_id,
        taxpayer_name=company.name,
        period=date(2026, 11, 30),
        reference="42",
        principal_amount=Decimal("100.00"),
        penalty_amount=Decimal("2.00"),
        interest_amount=Decimal("3.00"),
        due_date=date(2026, 12, 18),
        payment_date=date(2026, 12, 18),
        payer_reference="DARF-01",
        our_number="000001",
    )
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2026, 12, 17, 9, 30),
        payments=(payment,),
        test_mode=True,
    )

    result = PagForGenerator().generate(remittance)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa de DARF.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa de DARF retornou sem conteúdo.")
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
