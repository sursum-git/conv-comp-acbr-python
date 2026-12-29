"""Gera folha Inter fictícia; requer instalação do pacote ou PYTHONPATH=src."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (AccountPayment, BankAccount, Beneficiary, Company, InterPagForGenerator,
                    InterPayrollPayment, PaymentRemittance, PostalAddress)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, nargs="?", default=Path("folha_inter.rem"))
    args = parser.parse_args()
    company = Company("Empresa Modelo", "12345678000195", BankAccount("077", "1", "9", "12345", "6"), "")
    employee = Beneficiary("Empregado Exemplo", "01234567890", BankAccount("077", "1", "9", "98765", "7"))
    payment = AccountPayment(employee, date(2027, 1, 11), Decimal("123.45"), "FOLHA-1", "000")
    address = PostalAddress("Rua Exemplo", "10", "Sao Paulo", "01001000", "SP")
    payroll = InterPayrollPayment(payment, date(2027, 1, 12), address)
    remittance = PaymentRemittance(company, 1, datetime(2027, 1, 8, 10, 0), (payroll,))
    result = InterPagForGenerator().generate_payroll(remittance)
    if result.errors:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
