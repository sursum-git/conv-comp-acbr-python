"""Gera remessa Pix BB por dados bancários com informações fictícias."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import BankAccount, Beneficiary, Company, PagForGenerator, PaymentRemittance, PixTransferPayment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, nargs="?", default=Path("pix_dados_bb.rem"))
    args = parser.parse_args()
    company = Company("Empresa Modelo", "12345678000195", BankAccount("001", "1234", "5", "123456", "7"),
                      "123456789")
    beneficiary = Beneficiary("Fornecedor Modelo", "11222333000181",
                              BankAccount("237", "1234", "5", "987654", "3", account_type="01"))
    payment = PixTransferPayment(beneficiary, date(2027, 1, 15), Decimal("125.00"),
                                 "00000100000100000001", None, pix_txid="PEDIDO42")
    remittance = PaymentRemittance(company, 1, datetime(2027, 1, 14, 9, 30), (payment,), test_mode=True)
    result = PagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
