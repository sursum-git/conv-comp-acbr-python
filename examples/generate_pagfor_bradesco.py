"""Gera uma remessa Multipag Bradesco, inclusive DARJ compatível com ACBr, com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    BoletoPayment,
    BradescoOrderPayment,
    BradescoRetentionPayment,
    BradescoPagForGenerator,
    Cnab240Retention,
    Company,
    ConcessionPayment,
    DarjPayment,
    DarfSimplesPayment,
    FGTSPayment,
    GareSpPayment,
    IdentifiedParty,
    IpvaPayment,
    DpvatPayment,
    LicensingPayment,
    PaymentRemittance,
    PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modalidade = parser.add_mutually_exclusive_group()
    modalidade.add_argument("--boleto", action="store_true", help="gera um título Bradesco em reais")
    modalidade.add_argument("--pix", action="store_true", help="gera um pagamento por QR Code estático")
    modalidade.add_argument("--concessionaria", action="store_true", help="gera uma conta de concessionária")
    modalidade.add_argument("--fgts", action="store_true", help="gera uma guia FGTS com O e W1")
    modalidade.add_argument("--gare-sp", action="store_true", help="gera uma GARE-SP ICMS no segmento N4")
    modalidade.add_argument("--darf-simples", action="store_true", help="gera uma DARF Simples no segmento N3")
    modalidade.add_argument("--ipva", action="store_true", help="gera IPVA no segmento N5")
    modalidade.add_argument("--dpvat", action="store_true", help="gera DPVAT no segmento N6")
    modalidade.add_argument("--licenciamento", action="store_true", help="gera licenciamento no segmento N7")
    modalidade.add_argument("--op", action="store_true", help="gera uma Ordem de Pagamento à disposição")
    modalidade.add_argument("--folha", action="store_true", help="gera uma folha salarial em conta corrente Bradesco")
    modalidade.add_argument("--darj-acbr", action="store_true", help="gera DARJ N8 no perfil compatível com ACBr")
    modalidade.add_argument("--retencoes", action="store_true", help="gera crédito em conta com retenções no segmento C")
    parser.add_argument(
        "saida",
        nargs="?",
        type=Path,
        default=Path("pagamentos_bradesco.rem"),
        help="caminho da remessa (padrão: pagamentos_bradesco.rem)",
    )
    args = parser.parse_args()

    company = Company(
        name="Comércio Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount(
            bank_code="237",
            branch_number="1234",
            branch_digit="5",
            account_number="123456",
            account_digit="7",
        ),
        agreement_code="CONVENIO123",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo",
        tax_id="01234567890",
        bank_account=BankAccount(
            bank_code="237",
            branch_number="9876",
            branch_digit="5",
            account_number="654321",
            account_digit="4",
        ),
    )
    if args.folha:
        employee = Beneficiary(
            name="Empregado Exemplo",
            tax_id="52998224725",
            bank_account=BankAccount(
                bank_code="237",
                branch_number="9876",
                branch_digit="5",
                account_number="654321",
                account_digit="4",
            ),
        )
        payment = AccountPayment(
            beneficiary=employee, payment_date=date(2026, 12, 18), amount=Decimal("123.45"),
            reference="FOLHA-001", clearing_house_code="000",
        )
    elif args.op:
        payment = BradescoOrderPayment(
            beneficiary=IdentifiedParty("Favorecido OP", "52998224725"),
            destination_account=BankAccount(
                bank_code="237", branch_number="9876", branch_digit="5",
                account_number="654321", account_digit="4",
            ),
            clearing_house_code="000",
            payment_date=date(2026, 12, 18), amount=Decimal("123.45"), reference="OP-001",
            receipt_message="RETIRE COM DOCUMENTO",
            address=PostalAddress("Rua Exemplo", "42", "Fortaleza", "60000000", "CE"),
            due_date=date(2026, 12, 20), document_amount=Decimal("123.45"),
            beneficiary_document="OP-FAV-001",
        )
    elif args.boleto or args.pix:
        payment = BoletoPayment(
            barcode="2379" + "1" * 40, beneficiary_name=beneficiary.name, due_date=date(2026, 12, 18),
            title_amount=Decimal("123.45"), discount=Decimal("0"), addition=Decimal("0"),
            payment_date=date(2026, 12, 18), payment_amount=Decimal("123.45"),
            payer_reference="NF-001", our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=IdentifiedParty(beneficiary.name, beneficiary.tax_id),
            pix_key="fornecedor@example.com" if args.pix else None,
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="846" + "0" * 41, concessionaire_name="Companhia de Água",
            due_date=date(2026, 12, 20), payment_date=date(2026, 12, 18),
            payment_amount=Decimal("123.45"), payer_reference="AGUA-001",
        )
    elif args.fgts:
        payment = FGTSPayment(
            revenue_code="418", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name=company.name, barcode="85630000001234501810000000000000000000000001",
            fgts_identifier="FGTS-EXEMPLO", seal_number="LACRE-1", seal_digit="D1",
            payment_date=date(2026, 12, 18), payment_amount=Decimal("123.45"),
            payer_reference="FGTS-001", due_date=date(2026, 12, 20),
        )
    elif args.gare_sp:
        payment = GareSpPayment(
            tax_type="ICMS", revenue_code="0462", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            due_date=date(2026, 12, 20), state_registration="123456789012", label_number="54321",
            reference="112026", installment_number="1", revenue_amount=Decimal("123.45"),
            penalty_amount=Decimal("0"), interest_amount=Decimal("0"), payment_date=date(2026, 12, 18),
            payer_reference="GARE-001", our_number="",
        )
    elif args.darf_simples:
        payment = DarfSimplesPayment(
            taxpayer_tax_id=company.tax_id, taxpayer_name=company.name, period=date(2026, 11, 30),
            gross_revenue=Decimal("1234.56"), percentage=Decimal("6.00"), principal_amount=Decimal("74.07"),
            penalty_amount=Decimal("0"), interest_amount=Decimal("0"), payment_date=date(2026, 12, 18),
            payer_reference="SIMPLES-001", our_number="",
        )
    elif args.ipva:
        payment = IpvaPayment(
            revenue_code="1234", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            exercise="2026", renavam="123456789", state="SP", municipality="35503", plate="ABC1234",
            payment_option="3", new_renavam="123456789012", amount=Decimal("123.45"),
            payment_date=date(2026, 12, 18), payer_reference="IPVA-001", our_number="",
        )
    elif args.dpvat:
        payment = DpvatPayment(
            revenue_code="1234", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            exercise="2026", renavam="123456789", state="SP", municipality="35503", plate="ABC1234",
            new_renavam="123456789012", amount=Decimal("123.45"),
            payment_date=date(2026, 12, 18), payer_reference="DPVAT-001", our_number="",
        )
    elif args.licenciamento:
        payment = LicensingPayment(
            revenue_code="1234", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            exercise="2026", renavam="123456789", state="SP", municipality="35503", plate="ABC1234",
            withdrawal_option="1", new_renavam="123456789012", amount=Decimal("123.45"),
            payment_date=date(2026, 12, 18), payer_reference="LIC-001", our_number="",
        )
    elif args.darj_acbr:
        payment = DarjPayment(
            revenue_code="59", taxpayer_tax_id=company.tax_id, taxpayer_name=company.name,
            state_registration="12345678", origin_document="ABC123", principal_amount=Decimal("125.00"),
            monetary_update_amount=Decimal("0"), mora_amount=Decimal("0"), penalty_amount=Decimal("0"),
            due_date=date(2026, 12, 20), period_or_installment="122026", payment_date=date(2026, 12, 18),
            payer_reference="DARJ-001", our_number="",
        )
    else:
        payment = AccountPayment(
            beneficiary=beneficiary, payment_date=date(2026, 12, 18), amount=Decimal("123.45"),
            reference="NF-001", clearing_house_code="000",
        )
        if args.retencoes:
            payment = BradescoRetentionPayment(
                payment,
                (
                    Cnab240Retention(
                        income_tax=Decimal("1.23"),
                        service_tax=Decimal("0.50"),
                        other_deductions=Decimal("2.00"),
                        substitute_account=BankAccount("237", "4321", "0", "112233", "7"),
                        social_security=Decimal("3.00"),
                        payment_account="CRED-001",
                    ),
                ),
            )
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2026, 12, 17, 9, 30),
        payments=(payment,),
        test_mode=False,
    )

    options = {"darj_profile": "acbr_compatibility"} if args.darj_acbr else {}
    if args.ipva or args.dpvat or args.licenciamento:
        options["tax_profile"] = "febraban_compatibility"
    generator = BradescoPagForGenerator()
    result = generator.generate_payroll(remittance) if args.folha else generator.generate(remittance, **options)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa Bradesco.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa Bradesco retornou sem conteúdo.")
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
