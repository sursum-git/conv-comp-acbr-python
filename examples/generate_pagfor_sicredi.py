"""Gera remessas Sicredi de exemplo para pagamentos, folha, boletos, QR Pix e tributos."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarjPayment, GpsPayment,
    IdentifiedParty, PaymentRemittance, SicrediAccountDocument, SicrediPagForGenerator,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--boleto", action="store_true", help="Gera um boleto de outro banco.")
    modes.add_argument("--pix", action="store_true", help="Gera uma cobrança Pix por QR dinâmico.")
    modes.add_argument("--ted-ispb", action="store_true", help="Gera TED atual por ISPB (câmara 888).")
    modes.add_argument("--documento-conta", action="store_true", help="Gera pagamento atual com vencimento e valor do documento no segmento B.")
    modes.add_argument("--gps", action="store_true", help="Gera uma GPS no segmento N.")
    modes.add_argument("--folha", action="store_true", help="Gera uma folha salarial C/30/01/042.")
    modes.add_argument("--concessionaria", action="store_true", help="Gera uma conta com código de barras no segmento O.")
    modes.add_argument("--darj-historico", action="store_true", help="Gera um DARJ N8 histórico para homologação.")
    parser.add_argument(
        "--leiaute-atual", action="store_true",
        help="Usa o perfil Sicredi atual 089/012 para GPS ou concessionária.",
    )
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_sicredi.rem"))
    args = parser.parse_args()
    company = Company("Cooperada Exemplo", "12345678000195", BankAccount("748", "1234", " ", "5378", "6"), "0142")
    if args.boleto or args.pix:
        payment = BoletoPayment(
            barcode="" if args.pix else "0019" + "0" * 40, beneficiary_name="Fornecedor Exemplo",
            due_date=date(2026, 12, 15), title_amount=Decimal("19.95"), discount=Decimal("0"),
            addition=Decimal("0"), payment_date=date(2026, 12, 15), payment_amount=Decimal("19.95"),
            payer_reference="NF-100", our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty("Fornecedor Exemplo", "01234567890"),
            pix_key="pix.exemplo.com.br/cob/NF100" if args.pix else None,
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="82600000000199500010000000000000000000000001", concessionaire_name="Companhia de Água",
            due_date=date(2026, 12, 17), payment_date=date(2026, 12, 15),
            payment_amount=Decimal("19.95"), payer_reference="AGUA-12",
        )
    elif args.gps:
        payment = GpsPayment(
            revenue_code="2100", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name=company.name, competence="112026", tax_amount=Decimal("125.00"),
            other_entities_amount=Decimal("0"), monetary_update_amount=Decimal("0"),
            payment_date=date(2026, 12, 15), payer_reference="GPS-11", our_number="",
        )
    elif args.folha:
        payment = AccountPayment(
            Beneficiary("Empregado Exemplo", "01234567890", BankAccount("748", "4321", "5", "321", "5", "X", "01")),
            date(2026, 12, 15), Decimal("19.95"), "FOLHA-100", "000",
        )
    elif args.ted_ispb:
        beneficiary = Beneficiary("Fornecedor TED ISPB", "01234567890", BankAccount("341", "4321", " ", "321", "5"))
        payment = AccountPayment(
            beneficiary, date(2026, 12, 15), Decimal("19.95"), "TED-ISPB-100", "888", "TED", "00010", "01234567",
        )
    elif args.darj_historico:
        payment = DarjPayment(
            revenue_code="59", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            state_registration="12345678", origin_document="ABC123", principal_amount=Decimal("125.00"),
            monetary_update_amount=Decimal("0"), mora_amount=Decimal("0"), penalty_amount=Decimal("0"),
            due_date=date(2026, 12, 15), period_or_installment="1", payment_date=date(2026, 12, 15),
            payer_reference="DARJ-1", our_number="",
        )
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("748", "4321", " ", "321", "5"))
        payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    if args.leiaute_atual and not (args.gps or args.concessionaria):
        parser.error("--leiaute-atual exige --gps ou --concessionaria.")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    generator = SicrediPagForGenerator()
    if args.folha:
        result = generator.generate_payroll(remittance)
    else:
        result = generator.generate(
            remittance, historical_taxes=args.darj_historico,
            concession_layout="current_089_012" if args.leiaute_atual else "legacy_082_042",
            account_layout="current_089_045" if args.ted_ispb or args.documento_conta else "legacy_082_042",
            account_documents=(SicrediAccountDocument(date(2026, 12, 16), Decimal("19.95")),)
            if args.documento_conta else None,
        )
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
