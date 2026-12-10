"""Gera uma remessa CECRED de crédito em conta ou boletos com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, CecredPagForGenerator,
    Company, IdentifiedParty, PaymentRemittance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boleto", action="store_true", help="Gera um boleto convencional.")
    mode.add_argument("--dda", action="store_true", help="Gera um boleto com vínculo DDA e segmento J53.")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_cecred.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("085", "1234", "0", "5378", "6"), "1")
    if args.boleto or args.dda:
        payer = IdentifiedParty("Pagador original", "01234567890") if args.dda else IdentifiedParty(company.name, company.tax_id)
        payment = BoletoPayment(
            "2379" + "0" * 40, "Fornecedor Exemplo", date(2026, 12, 20), Decimal("19.95"),
            Decimal("0"), Decimal("0"), date(2026, 12, 15), Decimal("19.95"), "NF-100", "123",
            payer, IdentifiedParty("Fornecedor Exemplo", "12345678000196"),
        )
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("085", "4321", "0", "321", "5"))
        payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = CecredPagForGenerator().generate(remittance, dda=args.dda)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
