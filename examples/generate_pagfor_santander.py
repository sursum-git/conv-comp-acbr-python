"""Gera remessas Santander fictícias, inclusive licenciamento e outras guias."""

import argparse
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarjPayment, DpvatPayment, FGTSPayment,
    GareSpPayment, LicensingPayment,
    IdentifiedParty, PaymentRemittance, PixTransferPayment, PostalAddress, SantanderJudicialTedPayment, SantanderOrderPayment, SantanderPagForGenerator,
    SantanderDpvatPayment, SantanderLicensingPayment, SantanderVehicleTaxQuery,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--boleto", action="store_true", help="Gera boleto de outro banco.")
    group.add_argument("--pix", action="store_true", help="Gera cobrança por QR Pix dinâmico.")
    group.add_argument("--pix-ispb", action="store_true", help="Gera Pix B05 por dados bancários e ISPB.")
    group.add_argument("--op-recibo", action="store_true", help="Gera Ordem de Pagamento/Recibo Santander.")
    group.add_argument("--ted-conta-pagamento", action="store_true", help="Gera TED para conta de pagamento.")
    group.add_argument("--ted-judicial", action="store_true", help="Gera TED judicial com dados fictícios.")
    group.add_argument("--concessionaria", action="store_true", help="Gera pagamento com código de arrecadação.")
    group.add_argument("--fgts", action="store_true", help="Gera guia FGTS com os segmentos O e W1.")
    group.add_argument("--gare-sp", action="store_true", help="Gera GARE-SP ICMS no segmento N4 do ACBr.")
    group.add_argument("--darj-acbr", action="store_true", help="Gera DARJ N8 no perfil compatível com ACBr.")
    group.add_argument("--consulta-veicular", action="store_true", help="Consulta IPVA sem emitir pagamento.")
    group.add_argument("--dpvat-pr", action="store_true", help="Gera pagamento fictício de DPVAT do Paraná.")
    group.add_argument("--licenciamento-correios", action="store_true", help="Gera licenciamento fictício SP com envio de CRLV.")
    group.add_argument("--folha", action="store_true", help="Gera folha Santander com segmentos A e B por empregado.")
    group.add_argument("--folha-multilote", action="store_true", help="Gera folha com lotes distintos para corrente e poupança.")
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_santander.rem"))
    args = parser.parse_args()
    company = Company(
        "Comércio Modelo", "12345678000195", BankAccount("033", "1234", " ", "123456", "7"),
        agreement_code="00331234000000000007",
    )
    if args.op_recibo:
        payment = SantanderOrderPayment(
            beneficiary=IdentifiedParty("Favorecido OP", "52998224725"),
            withdrawal_branch="00000", payment_date=date(2026, 12, 18), amount=Decimal("123.45"),
            reference="OP-100", receipt_message="RETIRE COM DOCUMENTO",
            address=PostalAddress("Rua Exemplo", "42", "Fortaleza", "60000000", "CE"),
            due_date=date(2026, 12, 18), document_amount=Decimal("123.45"),
        )
    elif args.ted_judicial:
        beneficiary = Beneficiary("Tribunal Exemplo", "12345678000195", BankAccount("001", "1234", " ", "56789", "1"))
        account_payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "JUD-100", "018", "TED", "00012")
        payment = SantanderJudicialTedPayment(account_payment, "123456789012345678", "52998224725")
    elif args.ted_conta_pagamento:
        beneficiary = Beneficiary(
            "Conta de Pagamento", "01234567890",
            BankAccount("001", "", "", "", "", account_type="02", payment_account_number="00000000000000004567"),
        )
        payment = AccountPayment(
            beneficiary, date(2026, 12, 18), Decimal("123.45"), "TED-100", "018", "TED", "00010",
        )
    elif args.pix_ispb:
        beneficiary = Beneficiary(
            "Favorecido Pix ISPB", "01234567890", BankAccount("000", "9876", " ", "456", "4"),
        )
        payment = PixTransferPayment(
            beneficiary, date(2026, 12, 18), Decimal("123.45"), "PIX-ISPB-100", None, ispb="01234567",
        )
    elif args.boleto or args.pix:
        payment = BoletoPayment(
            barcode="" if args.pix else "3419" + "0" * 40, beneficiary_name="Fornecedor Exemplo",
            due_date=date(2026, 12, 18), title_amount=Decimal("0" if args.pix else "123.45"),
            discount=Decimal("0"), addition=Decimal("0"), payment_date=date(2026, 12, 18),
            payment_amount=Decimal("123.45"), payer_reference="NF-100", our_number="",
            payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty("Fornecedor Exemplo", "01234567890"),
            pix_key="pix.exemplo.com.br/cob/abc" if args.pix else None,
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="82660000001234500010000000000000000000000000", concessionaire_name="Águas Exemplo",
            due_date=date(2026, 12, 18), payment_date=date(2026, 12, 17),
            payment_amount=Decimal("123.45"), payer_reference="AGUA-100",
        )
    elif args.fgts:
        payment = FGTSPayment(
            revenue_code="418", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name=company.name, barcode="85630000001234501810000000000000000000000001",
            fgts_identifier="FGTS-100", seal_number="LACRE-100", seal_digit="1",
            payment_date=date(2026, 12, 17), payment_amount=Decimal("123.45"),
            payer_reference="FGTS-100", due_date=date(2026, 12, 18),
        )
    elif args.gare_sp:
        payment = GareSpPayment(
            tax_type="ICMS", revenue_code="1234", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            due_date=date(2026, 12, 18), state_registration="123456789012", label_number="1234567890123",
            reference="122026", installment_number="1", revenue_amount=Decimal("123.45"),
            penalty_amount=Decimal("0"), interest_amount=Decimal("0"), payment_date=date(2026, 12, 17),
            payer_reference="GARE-100", our_number="",
        )
    elif args.darj_acbr:
        payment = DarjPayment(
            revenue_code="59", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            state_registration="12345678", origin_document="ABC123", principal_amount=Decimal("125.00"),
            monetary_update_amount=Decimal("0"), mora_amount=Decimal("0"), penalty_amount=Decimal("0"),
            due_date=date(2026, 12, 18), period_or_installment="122026", payment_date=date(2026, 12, 17),
            payer_reference="DARJ-100", our_number="",
        )
    elif args.dpvat_pr:
        payment = SantanderDpvatPayment(
            DpvatPayment(
                revenue_code="", taxpayer_tax_id="52998224725", taxpayer_name="Contribuinte Exemplo",
                exercise="2019", renavam="123456789", state="PR", municipality="12345", plate="ABC1234",
                new_renavam="", amount=Decimal("59.75"), payment_date=date(2026, 12, 18),
                payer_reference="DPVAT-PR", our_number="",
            ),
            payment_option="4",
        )
    elif args.licenciamento_correios:
        payment = SantanderLicensingPayment(
            LicensingPayment(
                revenue_code="", taxpayer_tax_id="52998224725", taxpayer_name="Contribuinte Exemplo",
                exercise="2026", renavam="123456789", state="SP", municipality="00001", plate="ABC1234",
                withdrawal_option="1", new_renavam="", amount=Decimal("60.25"),
                payment_date=date(2026, 12, 18), payer_reference="LIC-SP", our_number="",
            ),
            shipping_fee=Decimal("12.50"),  # Valor fictício: informe a taxa real aplicável.
        )
    elif args.consulta_veicular:
        payment = SantanderVehicleTaxQuery(
            tax_kind="IPVA", taxpayer_tax_id="52998224725", taxpayer_name="Contribuinte Exemplo",
            exercise="2026", renavam="123456789", new_renavam="", state="SP", municipality="00001",
            plate="ABC1234", payment_option="1", withdrawal_option="", query_date=date(2026, 12, 18),
            payer_reference="CONSULTA-100",
        )
    elif args.folha or args.folha_multilote:
        beneficiary = Beneficiary("Empregado Exemplo", "52998224725", BankAccount("033", "9876", " ", "456", "4"))
        payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "FOLHA-100", "000")
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("033", "9876", " ", "456", "4"))
        payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("123.45"), "NF-100", "000")
    remittance = PaymentRemittance(
        company, sequence=11, generated_at=datetime(2026, 12, 17, 9, 30), payments=(payment,), test_mode=False,
    )
    options = {"darj_profile": "acbr_compatibility"} if args.darj_acbr else {}
    generator = SantanderPagForGenerator()
    if args.folha_multilote:
        savings_account = replace(payment.beneficiary.bank_account, account_type="03")
        savings_employee = replace(payment.beneficiary, bank_account=savings_account)
        savings_payment = replace(payment, beneficiary=savings_employee, reference="FOLHA-200")
        savings_remittance = replace(remittance, payments=(savings_payment,))
        result = generator.generate_payroll_batches(
            (remittance, savings_remittance), credit_history_codes=({"FOLHA-100": "2007"}, None),
        )
    elif args.folha:
        result = generator.generate_payroll(remittance)
    elif args.consulta_veicular:
        result = generator.generate_vehicle_tax_query(remittance)
    else:
        result = generator.generate(remittance, **options)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
