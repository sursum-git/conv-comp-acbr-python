"""Gera uma remessa Caixa de teste para conta, depósito judicial, OP, boleto, concessionária, FGTS ou GARE-SP."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, CaixaJudicialDepositPayment, CaixaPagForConfig,
    CaixaPagForGenerator, CaixaOrderPayment, Company, ConcessionPayment, FGTSPayment, GareSpPayment,
    IdentifiedParty, PaymentRemittance, PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--boleto", action="store_true", help="Gerar boleto de outro banco com J/J52.")
    modes.add_argument("--concessionaria", action="store_true", help="Gerar conta de arrecadação com segmento O.")
    modes.add_argument("--fgts", action="store_true", help="Gerar guia FGTS Caixa com O/W1.")
    modes.add_argument("--gare-sp", action="store_true", help="Gerar GARE-SP ICMS no segmento N4 do ACBr.")
    modes.add_argument("--ordem-pagamento", action="store_true", help="Gerar OP Caixa à disposição com A/B.")
    modes.add_argument("--deposito-judicial", action="store_true", help="Gerar guia judicial Caixa com A/B, forma 71.")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_caixa.rem"))
    args = parser.parse_args()

    company = Company(
        name="Comércio Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount("104", "1234", "5", "000300000133", "7"),
        agreement_code="123456010007",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo",
        tax_id="01234567890",
        bank_account=BankAccount("104", "9876", "5", "000100000456", "4"),
    )
    if args.boleto:
        payment = BoletoPayment(
            barcode="3419" + "0" * 40, beneficiary_name=beneficiary.name, due_date=date(2026, 12, 18),
            title_amount=Decimal("123.45"), discount=Decimal("0"), addition=Decimal("0"),
            payment_date=date(2026, 12, 18), payment_amount=Decimal("123.45"),
            payer_reference="1", our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty(beneficiary.name, beneficiary.tax_id),
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="84610000000362700060002000102000000457986596", concessionaire_name="Água Exemplo",
            due_date=date(2026, 12, 18), payment_date=date(2026, 12, 18),
            payment_amount=Decimal("36.27"), payer_reference="1",
        )
    elif args.fgts:
        payment = FGTSPayment(
            revenue_code="0418", contributor_type="CNPJ", contributor_id="12345678000195",
            contributor_name=company.name, barcode="85650000000362701810002000102000000457986596",
            fgts_identifier="0000000187963460", seal_number="", seal_digit="",
            payment_date=date(2026, 12, 18), payment_amount=Decimal("36.27"), payer_reference="1",
            due_date=date(2026, 12, 18), concessionaire_name="FGTS",
        )
    elif args.gare_sp:
        payment = GareSpPayment(
            tax_type="ICMS", revenue_code="1234", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            due_date=date(2026, 12, 18), state_registration="123456789012", label_number="1234567890123",
            reference="122026", installment_number="1", revenue_amount=Decimal("123.45"),
            penalty_amount=Decimal("0"), interest_amount=Decimal("0"), payment_date=date(2026, 12, 18),
            payer_reference="1", our_number="GARE-100",
        )
    elif args.deposito_judicial:
        payment = CaixaJudicialDepositPayment(
            beneficiary=IdentifiedParty("Juizo Federal Exemplo", "01234567890"),
            address=PostalAddress(
                street="Rua do Foro", number="123", complement="Sala 5", neighborhood="Centro",
                city="Brasilia", postal_code="70000000", state="DF",
            ),
            payment_date=date(2026, 12, 18), amount=Decimal("123.45"), reference="1",
            judicial_identifier="031234567890123456",
        )
    elif args.ordem_pagamento:
        payment = CaixaOrderPayment(
            AccountPayment(
                beneficiary=beneficiary, payment_date=date(2026, 12, 18),
                amount=Decimal("123.45"), reference="1", clearing_house_code="700", transfer_method="OP",
            ),
            beneficiary_document="FORNECEDOR-OP", destination_account_type="0",
        )
    else:
        payment = AccountPayment(
            beneficiary=beneficiary, payment_date=date(2026, 12, 18),
            amount=Decimal("123.45"), reference="1", clearing_house_code="000",
        )
    remittance = PaymentRemittance(
        company=company, sequence=1, generated_at=datetime(2026, 12, 17, 9, 30),
        payments=(payment,), test_mode=True,
    )
    config = CaixaPagForConfig(transmission_parameter="07", environment="T")
    result = CaixaPagForGenerator(config).generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
