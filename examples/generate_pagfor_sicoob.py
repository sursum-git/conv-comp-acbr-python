"""Gera uma remessa Sicoob de crédito, folha, boleto, arrecadação, FGTS ou DARJ com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarjPayment,
    FGTSPayment, IdentifiedParty, PaymentRemittance, SicoobPagForGenerator,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--boleto", action="store_true", help="Gera um boleto de outro banco.")
    modes.add_argument("--concessionaria", action="store_true", help="Gera uma conta de concessionária.")
    modes.add_argument("--fgts", action="store_true", help="Gera uma guia FGTS com os segmentos O e W1.")
    modes.add_argument("--darj-acbr", action="store_true", help="Gera DARJ N8 no perfil compatível com ACBr.")
    modes.add_argument("--folha", action="store_true", help="Gera crédito interno no serviço de folha.")
    modes.add_argument("--poupanca", action="store_true", help="Gera crédito em poupança Sicoob na forma 05.")
    modes.add_argument(
        "--ted-mesma-titularidade", action="store_true", help="Gera TED própria na forma 43.",
    )
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_sicoob.rem"))
    args = parser.parse_args()
    company = Company(
        "Comércio Modelo", "12345678000195", BankAccount("756", "1234", "5", "123456", "7"),
        agreement_code="3984",
    )
    if args.boleto:
        payment = BoletoPayment(
            barcode="0019" + "0" * 40, beneficiary_name="Fornecedor Exemplo", due_date=date(2026, 12, 18),
            title_amount=Decimal("123.45"), discount=Decimal("0"), addition=Decimal("0"),
            payment_date=date(2026, 12, 18), payment_amount=Decimal("123.45"), payer_reference="NF-100",
            our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty("Fornecedor Exemplo", "01234567890"),
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="8" + "1" * 43, concessionaire_name="Companhia de Água",
            due_date=date(2026, 12, 19), payment_date=date(2026, 12, 18),
            payment_amount=Decimal("123.45"), payer_reference="AGUA-100",
        )
    elif args.fgts:
        payment = FGTSPayment(
            revenue_code="418", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name=company.name, barcode="85630000001234501810000000000000000000000001",
            fgts_identifier="FGTS-100", seal_number="LACRE-100", seal_digit="1",
            payment_date=date(2026, 12, 18), payment_amount=Decimal("123.45"),
            payer_reference="FGTS-100", due_date=date(2026, 12, 19),
        )
    elif args.darj_acbr:
        payment = DarjPayment(
            revenue_code="59", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            state_registration="12345678", origin_document="ABC123", principal_amount=Decimal("125.00"),
            monetary_update_amount=Decimal("0"), mora_amount=Decimal("0"), penalty_amount=Decimal("0"),
            due_date=date(2026, 12, 19), period_or_installment="122026", payment_date=date(2026, 12, 18),
            payer_reference="DARJ-100", our_number="",
        )
    elif args.poupanca:
        beneficiary = Beneficiary(
            "Fornecedor Exemplo", "01234567890", BankAccount("756", "9876", "1", "456", "4", account_type="03"),
        )
        payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "POUP-100", "000")
    elif args.ted_mesma_titularidade:
        beneficiary = Beneficiary(
            company.name, company.tax_id, BankAccount("341", "9876", " ", "456", "4"),
        )
        payment = AccountPayment(
            beneficiary, date(2026, 12, 18), Decimal("123.45"), "TED-PROPRIA", "018",
            transfer_method="TED", transfer_code="00010",
        )
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("756", "9876", "1", "456", "4"))
        payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "NF-100", "000")
    remittance = PaymentRemittance(
        company, sequence=11, generated_at=datetime(2026, 12, 17, 9, 30), payments=(payment,),
        test_mode=False,
    )
    generator = SicoobPagForGenerator()
    options = {"darj_profile": "acbr_compatibility"} if args.darj_acbr else {}
    result = (generator.generate_payroll(remittance, payroll_name="Folha exemplo") if args.folha
              else generator.generate(remittance, **options))
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
