"""Gera uma remessa Safra de crédito em conta, boleto ou QR Pix com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, IdentifiedParty,
                    PaymentRemittance, SafraPagForGenerator)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_safra.rem"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boleto", action="store_true", help="Gerar boleto emitido pelo Safra.")
    mode.add_argument("--pix", action="store_true", help="Gerar cobrança Pix por QR Code.")
    args = parser.parse_args()
    origin = BankAccount("422", "123", " ", "45678", "2", account_type="01")
    company = Company("Empresa Exemplo", "12345678000195", origin, "CONV-01")
    payment_date, amount = date(2026, 12, 15), Decimal("19.95")
    if args.boleto or args.pix:
        supplier = IdentifiedParty("Fornecedor Exemplo", "01234567890")
        payment = BoletoPayment(
            barcode="" if args.pix else "4229" + "0" * 40, beneficiary_name=supplier.name,
            due_date=None if args.pix else payment_date, title_amount=Decimal(0) if args.pix else amount,
            discount=Decimal(0), addition=Decimal(0), payment_date=payment_date, payment_amount=amount,
            payer_reference="NF-100", our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=supplier, pix_key="exemplo@example.com" if args.pix else None,
        )
    else:
        supplier = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("422", "12", "9", "9876", "3"))
        payment = AccountPayment(supplier, payment_date, amount, "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = SafraPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
