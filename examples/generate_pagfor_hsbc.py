"""Gera uma remessa fictícia de pagamento a concessionária no leiaute HSBC 020."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Company, ConcessionPayment, HsbcPagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("concessionaria_hsbc.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("269", "1", " ", "3245", "8"), "Conv-01")
    day = date(2026, 12, 15)
    payment = ConcessionPayment("8" + "0" * 43, "Agua Exemplo", day, day, Decimal("19.95"), "Conta-01")
    result = HsbcPagForGenerator().generate(PaymentRemittance(company, 1, datetime(2026, 12, 10, 10), (payment,)))
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
