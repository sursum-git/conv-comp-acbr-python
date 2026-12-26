"""Gera uma remessa CECRED de conta, boleto ou arrecadação com dados fictícios."""

import argparse
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, CecredPagForGenerator,
    Company, ConcessionPayment, DarjPayment, IdentifiedParty, PaymentRemittance,
)
from _pagfor_federal_tax import federal_tax_payment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boleto", action="store_true", help="Gera um boleto convencional.")
    mode.add_argument("--dda", "--d", "--dd", action="store_true", help="Gera um boleto com vínculo DDA e segmento J53.")
    mode.add_argument("--dda-misto", action="store_true", help="Gera dois boletos, com DDA apenas no primeiro.")
    mode.add_argument("--concessionaria", action="store_true", help="Gera uma conta de arrecadação no perfil ACBr.")
    mode.add_argument("--tributo", choices=("gps", "darf", "darf-simples"), help="Gera N1, N2 ou N3 ACBr.")
    mode.add_argument("--darj-acbr", action="store_true", help="Gera N8 DARJ de compatibilidade ACBr.")
    parser.add_argument("--servico", default="22", help="Código de serviço ACBr para --concessionaria (padrão: 22).")
    parser.add_argument("--forma", default="11", help="Forma de lançamento ACBr para --concessionaria (padrão: 11).")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_cecred.rem"))
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("085", "1234", "0", "5378", "6"), "1")
    options = {}
    if args.tributo:
        payment = federal_tax_payment(args.tributo, company, date(2026, 12, 15))
        payments = (payment,)
        options = {"tax_profile": "acbr_compatibility"}
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
            Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3",
            date(2026, 12, 15), "", "",
        )
        payments = (payment,)
        options = {"darj_profile": "acbr_compatibility"}
    elif args.concessionaria:
        payment = ConcessionPayment(
            "82680000000180700010000000000000000000000001", "Águas Exemplo",
            date(2026, 12, 20), date(2026, 12, 15), Decimal("19.95"), "GUIA-100", "123",
        )
        payments = (payment,)
    elif args.boleto or args.dda or args.dda_misto:
        dda_linked = args.dda or args.dda_misto
        company_payer = IdentifiedParty(company.name, company.tax_id)
        payer = IdentifiedParty("Pagador original", "01234567890") if dda_linked else company_payer
        payment = BoletoPayment(
            "2379" + "0" * 40, "Fornecedor Exemplo", date(2026, 12, 20), Decimal("19.95"),
            Decimal("0"), Decimal("0"), date(2026, 12, 15), Decimal("19.95"), "NF-100", "123",
            payer, IdentifiedParty("Fornecedor Exemplo", "12345678000196"),
            dda_linked=dda_linked,
        )
        payments = (payment,)
        if args.dda_misto:
            conventional = replace(
                payment, barcode="2379" + "0" * 39 + "1", payer_reference="NF-101",
                our_number="124", payer=company_payer, dda_linked=False,
            )
            payments = (payment, conventional)
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("085", "4321", "0", "321", "5"))
        payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
        payments = (payment,)
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), payments)
    generator = CecredPagForGenerator()
    if args.concessionaria:
        result = generator.generate(
            remittance,
            concession_profile="acbr_compatibility",
            concession_service=args.servico,
            concession_form=args.forma,
        )
    else:
        result = generator.generate(remittance, **options)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
