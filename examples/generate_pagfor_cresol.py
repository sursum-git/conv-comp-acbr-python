"""Gera uma remessa Cresol de crédito em conta ou boleto com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, CresolPagForGenerator,
    DarjPayment, IdentifiedParty, PaymentRemittance,
)
from _pagfor_federal_tax import federal_tax_payment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boleto", action="store_true", help="Gera um boleto de outro banco.")
    mode.add_argument("--concessionaria", action="store_true", help="Gera O no perfil de compatibilidade ACBr.")
    mode.add_argument("--tributo", choices=("gps", "darf", "darf-simples"), help="Gera N1, N2 ou N3 ACBr.")
    mode.add_argument("--darj-acbr", action="store_true", help="Gera N8 DARJ de compatibilidade ACBr.")
    parser.add_argument("--servico", default="22", help="Código de serviço ACBr para --concessionaria.")
    parser.add_argument("--forma", default="11", help="Forma de lançamento ACBr para --concessionaria.")
    parser.add_argument("--indicador-debito", default="01", help="Indicador Cresol 01, 02 ou 03.")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_cresol.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("133", "1234", "0", "5378", "6"), "1")
    options = {}
    if args.tributo:
        payment = federal_tax_payment(args.tributo, company, date(2026, 12, 15))
        options = {"tax_profile": "acbr_compatibility"}
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
            Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3",
            date(2026, 12, 15), "", "",
        )
        options = {"darj_profile": "acbr_compatibility"}
    elif args.boleto:
        payment = BoletoPayment(
            barcode="0019" + "0" * 40, beneficiary_name="Fornecedor Exemplo", due_date=date(2026, 12, 15),
            title_amount=Decimal("19.95"), discount=Decimal("0"), addition=Decimal("0"),
            payment_date=date(2026, 12, 15), payment_amount=Decimal("19.95"), payer_reference="NF-100",
            our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty("Fornecedor Exemplo", "01234567890"),
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            "82680000000180700010000000000000000000000001", "Água Exemplo",
            date(2026, 12, 15), date(2026, 12, 15), Decimal("19.95"), "Conta-100",
        )
        options = {
            "concession_profile": "acbr_compatibility",
            "concession_service": args.servico,
            "concession_form": args.forma,
            "concession_debit_indicator": args.indicador_debito,
        }
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("133", "4321", "0", "321", "5"))
        payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = CresolPagForGenerator().generate(remittance, **options)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
