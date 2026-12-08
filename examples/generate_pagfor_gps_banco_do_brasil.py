"""Gera uma remessa de GPS do Banco do Brasil com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Company, GpsPayment, PagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "saida",
        nargs="?",
        type=Path,
        default=Path("pagfor_gps_bb.cnab"),
        help="caminho da remessa (padrão: pagfor_gps_bb.cnab)",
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
    payment = GpsPayment(
        revenue_code="1007",
        contributor_type="NIT_PIS_PASEP",
        contributor_id="12345678901",
        contributor_name="Contribuinte Exemplo",
        competence="112026",
        tax_amount=Decimal("100.00"),
        other_entities_amount=Decimal("0.00"),
        monetary_update_amount=Decimal("0.00"),
        payment_date=date(2026, 12, 15),
        payer_reference="GPS-01",
        our_number="000001",
    )
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2026, 12, 14, 9, 30),
        payments=(payment,),
        test_mode=True,
    )

    result = PagForGenerator().generate(remittance)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa de GPS.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa de GPS retornou sem conteúdo.")
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
