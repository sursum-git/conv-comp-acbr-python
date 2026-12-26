"""Gera uma remessa fictícia de pagamento a concessionária no leiaute HSBC 020."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Company, ConcessionPayment, DarjPayment, HsbcPagForGenerator, PaymentRemittance
from _pagfor_federal_tax import federal_tax_payment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tributo", choices=("gps", "darf", "darf-simples"), help="Gera N1, N2 ou N3 ACBr.")
    mode.add_argument("--darj-acbr", action="store_true", help="Gera DARJ N8 de compatibilidade com o ACBr.")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("concessionaria_hsbc.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("269", "1", " ", "3245", "8"), "Conv-01")
    day = date(2026, 12, 15)
    if args.tributo:
        payment = federal_tax_payment(args.tributo, company, day)
        options = {"tax_profile": "acbr_compatibility"}
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
            Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", day, "", "",
        )
        options = {"darj_profile": "acbr_compatibility"}
    else:
        payment = ConcessionPayment("8" + "0" * 43, "Agua Exemplo", day, day, Decimal("19.95"), "Conta-01")
        options = {}
    result = HsbcPagForGenerator().generate(
        PaymentRemittance(company, 1, datetime(2026, 12, 10, 10), (payment,)), **options,
    )
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
