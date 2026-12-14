"""Gera uma remessa Banrisul de crédito em conta, boleto, Pix QR ou arrecadação com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, BanrisulPagForGenerator, Beneficiary, BoletoPayment,
    Company, ConcessionPayment, IdentifiedParty, PaymentRemittance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_banrisul.rem"))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--boleto", action="store_true", help="Gerar um boleto de outro banco.")
    modes.add_argument("--pix-qr", action="store_true", help="Gerar uma cobrança Pix por QR Code.")
    modes.add_argument("--concessionaria", action="store_true", help="Gerar uma conta de arrecadação.")
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("041", "1234", "0", "5378", "6"), "0142")
    day = date(2026, 12, 15)
    if args.boleto:
        beneficiary = IdentifiedParty("Fornecedor Exemplo", "01234567890")
        payment = BoletoPayment(
            "3419" + "0" * 40, beneficiary.name, day, Decimal("19.95"), Decimal("0"), Decimal("0"),
            day, Decimal("19.95"), "NF-100", "", IdentifiedParty(company.name, company.tax_id), beneficiary,
        )
    elif args.pix_qr:
        payment = BoletoPayment(
            "", "", day, Decimal("19.95"), Decimal("0"), Decimal("0"), day, Decimal("19.95"),
            "PIX-100", "", IdentifiedParty(company.name, company.tax_id), IdentifiedParty("", ""),
            pix_key="financeiro@exemplo.com", pix_txid="TXID-EXEMPLO",
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            "8263" + "00000001995" + "0" * 29, "Companhia de Água", day, day, Decimal("19.95"), "AGUA-100",
        )
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("041", "4321", "0", "321", "5"))
        payment = AccountPayment(beneficiary, day, Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = BanrisulPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
