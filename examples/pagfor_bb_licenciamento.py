"""Gera uma remessa de licenciamento do Banco do Brasil com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Company, LicensingPayment, PagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "saida",
        nargs="?",
        type=Path,
        default=Path("pagfor_bb_licenciamento.rem"),
        help="caminho da remessa (padrão: pagfor_bb_licenciamento.rem)",
    )
    args = parser.parse_args()

    company = Company(
        name="Comércio Modelo",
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
    payment = LicensingPayment(
        revenue_code="1234",
        taxpayer_tax_id=company.tax_id,
        taxpayer_name=company.name,
        exercise="2026",
        renavam="123456789",
        state="CE",
        municipality="01234",
        plate="ABC1D23",
        withdrawal_option="1",
        new_renavam="01234567890",
        amount=Decimal("43.21"),
        payment_date=date(2026, 12, 18),
        payer_reference="LIC-01",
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
        raise SystemExit(f"Falha na geração da remessa de licenciamento.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa de licenciamento retornou sem conteúdo.")
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
