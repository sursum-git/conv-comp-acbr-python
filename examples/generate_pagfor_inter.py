"""Gera uma remessa fictícia de crédito em conta ou de concessionária do Banco Inter."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, ConcessionPayment, InterPagForGenerator, PaymentRemittance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_inter.rem"))
    parser.add_argument("--concessionaria", action="store_true", help="Gerar uma conta de água no segmento O.")
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("077", "1", "9", "12345", "6"), "")
    if args.concessionaria:
        payment = ConcessionPayment(
            barcode="82640000000112500000000000000000000000000001", concessionaire_name="Água Exemplo",
            due_date=date(2026, 12, 20), payment_date=date(2026, 12, 15), payment_amount=Decimal("11.25"),
            payer_reference="Agua-Dezembro",
        )
    else:
        supplier = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("077", "1", "9", "23456", "7"))
        payment = AccountPayment(supplier, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = InterPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
