"""Gera pix_bb.rem no diretório corrente com dados fictícios."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    BankAccount,
    BoletoPayment,
    Company,
    IdentifiedParty,
    PagForGenerator,
    PaymentRemittance,
)


def main() -> None:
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
    beneficiary = IdentifiedParty(name="Fornecedor Modelo", tax_id="11222333000181")
    payment = BoletoPayment(
        barcode="23795142500000125001234567890123456789012345",
        beneficiary_name=beneficiary.name,
        due_date=date(2027, 1, 15),
        title_amount=Decimal("1250.00"),
        discount=Decimal("25.00"),
        addition=Decimal("0.00"),
        payment_date=date(2027, 1, 15),
        payment_amount=Decimal("1225.00"),
        payer_reference="NF-456",
        our_number="000456",
        payer=IdentifiedParty(name=company.name, tax_id=company.tax_id),
        beneficiary=beneficiary,
        pix_key="cobranca@example.com",
        pix_txid="PedidoPix456",
    )
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2027, 1, 14, 9, 30),
        payments=(payment,),
        test_mode=True,
    )

    result = PagForGenerator().generate(remittance)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa PIX.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa PIX retornou sem conteúdo.")
    Path("pix_bb.rem").write_bytes(result.content)


if __name__ == "__main__":
    main()
