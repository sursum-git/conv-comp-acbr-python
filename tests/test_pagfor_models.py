from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime
from decimal import Decimal
from typing import get_args, get_type_hints

import pytest

import pagfor
from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    BoletoPayment,
    Company,
    Diagnostic,
    GenerationResult,
    IdentifiedParty,
    ItauInvoice,
    ItauInvoicePayment,
    ItauPayrollPayment,
    ItauSalaryCardPayment,
    PaymentRemittance,
)


@pytest.fixture
def remittance() -> PaymentRemittance:
    company_account = BankAccount(
        bank_code="001",
        branch_number="0123",
        branch_digit="4",
        account_number="00005678",
        account_digit="9",
        branch_account_digit="0",
    )
    company = Company(
        name="Empresa Modelo",
        tax_id="01234567000189",
        bank_account=company_account,
        agreement_code="000012345",
    )
    internal_payment = AccountPayment(
        beneficiary=Beneficiary(
            name="Fornecedor Local",
            tax_id="01234567890",
            bank_account=BankAccount(
                bank_code="001",
                branch_number="0020",
                branch_digit="1",
                account_number="00000304",
                account_digit="5",
            ),
        ),
        payment_date=date(2026, 12, 7),
        amount=Decimal("12.34"),
        reference="PAG-001",
        clearing_house_code="000",
        transfer_method=None,
        transfer_code=None,
    )
    external_payment = AccountPayment(
        beneficiary=Beneficiary(
            name="Fornecedor Externo",
            tax_id="11234567000199",
            bank_account=BankAccount(
                bank_code="237",
                branch_number="0001",
                branch_digit="2",
                account_number="00000034",
                account_digit="5",
                branch_account_digit="6",
            ),
        ),
        payment_date=date(2026, 12, 8),
        amount=Decimal("98.70"),
        reference="PAG-002",
        clearing_house_code="018",
        transfer_method="TED",
        transfer_code="00010",
    )
    return PaymentRemittance(
        company=company,
        sequence=7,
        generated_at=datetime(2026, 12, 5, 9, 30),
        payments=(internal_payment, external_payment),
        test_mode=True,
    )


def test_remittance_keeps_company_identifiers_and_generation_data(remittance):
    assert remittance.company.name == "Empresa Modelo"
    assert remittance.company.tax_id == "01234567000189"
    assert remittance.company.agreement_code == "000012345"
    assert remittance.company.bank_account.bank_code == "001"
    assert remittance.company.bank_account.branch_number == "0123"
    assert remittance.company.bank_account.account_number == "00005678"
    assert remittance.company.bank_account.branch_account_digit == "0"
    assert remittance.sequence == 7
    assert remittance.generated_at == datetime(2026, 12, 5, 9, 30)
    assert remittance.test_mode is True


def test_remittance_keeps_internal_and_external_payments(remittance):
    internal, external = remittance.payments

    assert internal.reference == "PAG-001"
    assert internal.beneficiary.tax_id == "01234567890"
    assert internal.beneficiary.bank_account.bank_code == "001"
    assert internal.beneficiary.bank_account.branch_account_digit is None
    assert internal.payment_date == date(2026, 12, 7)
    assert internal.amount == Decimal("12.34")
    assert internal.clearing_house_code == "000"
    assert internal.transfer_method is None
    assert internal.transfer_code is None

    assert external.reference == "PAG-002"
    assert external.beneficiary.name == "Fornecedor Externo"
    assert external.beneficiary.bank_account.bank_code == "237"
    assert external.beneficiary.bank_account.branch_number == "0001"
    assert external.beneficiary.bank_account.branch_digit == "2"
    assert external.beneficiary.bank_account.account_number == "00000034"
    assert external.beneficiary.bank_account.account_digit == "5"
    assert external.beneficiary.bank_account.branch_account_digit == "6"
    assert external.payment_date == date(2026, 12, 8)
    assert external.amount == Decimal("98.70")
    assert external.clearing_house_code == "018"
    assert external.transfer_method == "TED"
    assert external.transfer_code == "00010"


def test_bank_account_keeps_payment_account_number_as_compatible_last_field():
    conventional = BankAccount("001", "1234", "5", "456", "7")
    payment_account = BankAccount("001", "", "", "", "", None, "02", "00000000000000004567")

    assert conventional.payment_account_number is None
    assert payment_account.account_type == "02"
    assert payment_account.payment_account_number == "00000000000000004567"


def test_payment_allows_omitting_ted_and_doc_fields(remittance):
    internal = remittance.payments[0]
    payment = AccountPayment(
        beneficiary=internal.beneficiary,
        payment_date=internal.payment_date,
        amount=internal.amount,
        reference=internal.reference,
        clearing_house_code=internal.clearing_house_code,
    )

    assert payment.transfer_method is None
    assert payment.transfer_code is None


def test_result_keeps_error_context_without_content():
    diagnostic = Diagnostic(
        code="missing_account",
        message="Conta do favorecido ausente.",
        field="account_number",
        reference="PAG-002",
    )
    result = GenerationResult(errors=(diagnostic,))

    assert result.content is None
    assert result.warnings == ()
    assert result.errors[0].code == "missing_account"
    assert result.errors[0].message == "Conta do favorecido ausente."
    assert result.errors[0].field == "account_number"
    assert result.errors[0].reference == "PAG-002"


def test_result_keeps_content_with_warnings():
    warning = Diagnostic(code="optional_field", message="Campo opcional ausente.")

    result = GenerationResult(content=b"remessa", warnings=(warning,))

    assert result.content == b"remessa"
    assert result.warnings == (warning,)
    assert result.errors == ()


def test_result_rejects_content_with_errors():
    error = Diagnostic(code="invalid_account", message="Conta inválida.")

    with pytest.raises(ValueError):
        GenerationResult(content=b"remessa", errors=(error,))


def test_public_models_are_frozen(remittance):
    payment = remittance.payments[0]
    diagnostic = Diagnostic(code="missing_account", message="Conta ausente.")
    result = GenerationResult(errors=(diagnostic,))

    for instance, field, value in (
        (remittance, "sequence", 8),
        (remittance.company, "name", "Outra Empresa"),
        (remittance.company.bank_account, "bank_code", "237"),
        (payment.beneficiary, "name", "Outro Fornecedor"),
        (payment, "amount", Decimal("99.99")),
        (diagnostic, "message", "Outro diagnóstico"),
        (result, "errors", ()),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(instance, field, value)


@pytest.fixture
def boleto_payment() -> BoletoPayment:
    return BoletoPayment(
        barcode="00193373700000001000500940144816060680935031",
        beneficiary_name="Fornecedor do Boleto",
        due_date=date(2026, 12, 10),
        title_amount=Decimal("10.00"),
        discount=Decimal("0.00"),
        addition=Decimal("0.00"),
        payment_date=date(2026, 12, 7),
        payment_amount=Decimal("10.00"),
        payer_reference="PAG-BOLETO-01",
        our_number="0000000123",
        payer=IdentifiedParty(name="Pagador", tax_id="01234567890"),
        beneficiary=IdentifiedParty(
            name="Fornecedor do Boleto", tax_id="01234567000189"
        ),
    )


def test_boleto_payment_keeps_conventional_boleto_fields(boleto_payment):
    assert boleto_payment.pix_key is None
    assert boleto_payment.pix_txid is None
    assert boleto_payment.barcode == "00193373700000001000500940144816060680935031"
    assert boleto_payment.beneficiary_name == "Fornecedor do Boleto"
    assert boleto_payment.due_date == date(2026, 12, 10)
    assert boleto_payment.title_amount == Decimal("10.00")
    assert boleto_payment.discount == Decimal("0.00")
    assert boleto_payment.addition == Decimal("0.00")
    assert boleto_payment.payment_date == date(2026, 12, 7)
    assert boleto_payment.payment_amount == Decimal("10.00")
    assert boleto_payment.payer_reference == "PAG-BOLETO-01"
    assert boleto_payment.our_number == "0000000123"


def test_boleto_payment_keeps_party_names_and_tax_ids(boleto_payment):
    assert boleto_payment.payer.name == "Pagador"
    assert boleto_payment.payer.tax_id == "01234567890"
    assert boleto_payment.beneficiary.name == "Fornecedor do Boleto"
    assert boleto_payment.beneficiary.tax_id == "01234567000189"


def test_boleto_models_are_frozen(boleto_payment):
    with pytest.raises(FrozenInstanceError):
        boleto_payment.payment_amount = Decimal("20.00")

    with pytest.raises(FrozenInstanceError):
        boleto_payment.payer.tax_id = "12345678901"


def test_public_darf_payment_model_preserves_revenue_code():
    payment = pagfor.DarfPayment(
        "0561",
        "01234567890",
        "Empresa X",
        date(2026, 11, 30),
        "1",
        Decimal("100.00"),
        Decimal("0"),
        Decimal("0"),
        date(2026, 12, 20),
        date(2026, 12, 20),
        "darf-1",
        "nosso-1",
    )

    assert payment.revenue_code == "0561"
    assert "DarfPayment" in pagfor.__all__


def test_public_gps_payment_model_is_accepted_in_remittance(remittance):
    assert "GpsPayment" in pagfor.__all__
    payment = pagfor.GpsPayment(
        revenue_code="0100",
        contributor_type="2",
        contributor_id="01234567000189",
        contributor_name="Empresa X",
        competence="112026",
        tax_amount=Decimal("100.00"),
        other_entities_amount=Decimal("20.00"),
        monetary_update_amount=Decimal("2.50"),
        payment_date=date(2026, 12, 18),
        payer_reference="gps-1",
        our_number="nosso-1",
    )
    gps_remittance = PaymentRemittance(
        company=remittance.company,
        sequence=remittance.sequence,
        generated_at=remittance.generated_at,
        payments=(payment,),
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.GpsPayment in get_args(payment_types)
    assert gps_remittance.payments[0].revenue_code == "0100"
    assert gps_remittance.payments[0].tax_amount == Decimal("100.00")
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.competence = "122026"


def test_public_darf_simples_payment_model_is_accepted_in_remittance(remittance):
    assert "DarfSimplesPayment" in pagfor.__all__
    payment = pagfor.DarfSimplesPayment(
        taxpayer_tax_id="01234567000189",
        taxpayer_name="Empresa X",
        period=date(2026, 11, 30),
        gross_revenue=Decimal("2000.00"),
        percentage=Decimal("5.25"),
        principal_amount=Decimal("105.00"),
        penalty_amount=Decimal("1.25"),
        interest_amount=Decimal("0.50"),
        payment_date=date(2026, 12, 18),
        payer_reference="darf-simples-1",
        our_number="nosso-1",
    )
    darf_remittance = PaymentRemittance(
        company=remittance.company,
        sequence=remittance.sequence,
        generated_at=remittance.generated_at,
        payments=(payment,),
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.DarfSimplesPayment in get_args(payment_types)
    assert darf_remittance.payments[0].gross_revenue == Decimal("2000.00")
    assert darf_remittance.payments[0].percentage == Decimal("5.25")
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.percentage = Decimal("10.00")


def test_caixa_order_payment_is_accepted_in_remittance_type(remittance):
    payment = pagfor.CaixaOrderPayment(
        replace(remittance.payments[0], transfer_method="OP", clearing_house_code="700"),
        "FAVORECIDO-0001", "0",
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.CaixaOrderPayment in get_args(payment_types)
    assert replace(remittance, payments=(payment,)).payments == (payment,)


def test_santander_order_payment_is_public_and_accepted_in_remittance_type(remittance):
    payment = pagfor.SantanderOrderPayment(
        pagfor.IdentifiedParty("Maria", "52998224725"), "00000", date(2026, 12, 18),
        Decimal("10.00"), "OP-SANT-MODEL",
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert "SantanderOrderPayment" in pagfor.__all__
    assert pagfor.SantanderOrderPayment in get_args(payment_types)
    assert replace(remittance, payments=(payment,)).payments == (payment,)
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.reference = "OUTRA"


def test_bradesco_order_payment_is_public_and_accepted_in_remittance_type(remittance):
    payment = pagfor.BradescoOrderPayment(
        pagfor.IdentifiedParty("Maria", "52998224725"),
        pagfor.BankAccount("237", "1234", "5", "318", "9"),
        "000", date(2026, 12, 18), Decimal("10.00"), "OP-BRAD-MODEL",
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert "BradescoOrderPayment" in pagfor.__all__
    assert pagfor.BradescoOrderPayment in get_args(payment_types)
    assert replace(remittance, payments=(payment,)).payments == (payment,)
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.reference = "OUTRA"


def test_public_gare_sp_payment_model_is_accepted_in_remittance(remittance):
    assert "GareSpPayment" in pagfor.__all__
    payment = pagfor.GareSpPayment(
        tax_type="ICMS",
        revenue_code="0462",
        taxpayer_tax_id="01234567000189",
        taxpayer_name="Empresa X",
        due_date=date(2026, 12, 20),
        state_registration="012345678901",
        label_number="001234567890",
        reference="112026",
        installment_number="001",
        revenue_amount=Decimal("100.00"),
        penalty_amount=Decimal("1.25"),
        interest_amount=Decimal("0.50"),
        payment_date=date(2026, 12, 18),
        payer_reference="gare-1",
        our_number="nosso-1",
    )
    gare_remittance = PaymentRemittance(
        company=remittance.company,
        sequence=remittance.sequence,
        generated_at=remittance.generated_at,
        payments=(payment,),
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.GareSpPayment in get_args(payment_types)
    assert gare_remittance.payments[0].tax_type == "ICMS"
    assert gare_remittance.payments[0].reference == "112026"
    assert gare_remittance.payments[0].revenue_amount == Decimal("100.00")
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.tax_type = "DR"


def test_public_dpvat_payment_model_is_accepted_in_remittance(remittance):
    assert "DpvatPayment" in pagfor.__all__
    payment = pagfor.DpvatPayment(
        revenue_code="012345",
        taxpayer_tax_id="01234567890",
        taxpayer_name="João da Silva",
        exercise="2026",
        renavam="012345678",
        state="CE",
        municipality="01234",
        plate="ABC1D23",
        new_renavam="000123456789",
        amount=Decimal("123.45"),
        payment_date=date(2026, 12, 8),
        payer_reference="DPVAT-01",
        our_number="01",
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.DpvatPayment in get_args(payment_types)
    (guide,) = replace(remittance, payments=(payment,)).payments
    assert guide is payment
    assert guide.new_renavam == "000123456789"
    assert guide.amount == Decimal("123.45")
    assert not hasattr(guide, "__dict__")
    assert not hasattr(guide, "payment_option")
    with pytest.raises(FrozenInstanceError):
        guide.amount = Decimal("100.00")


def test_public_licensing_payment_model_is_accepted_in_remittance(remittance):
    assert "LicensingPayment" in pagfor.__all__
    payment = pagfor.LicensingPayment(
        revenue_code="012345",
        taxpayer_tax_id="01234567890",
        taxpayer_name="João da Silva",
        exercise="2026",
        renavam="012345678",
        state="CE",
        municipality="01234",
        plate="ABC1D23",
        withdrawal_option="2",
        new_renavam="000123456789",
        amount=Decimal("123.45"),
        payment_date=date(2026, 12, 8),
        payer_reference="LIC-01",
        our_number="01",
    )

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert pagfor.LicensingPayment in get_args(payment_types)
    (guide,) = replace(remittance, payments=(payment,)).payments
    assert guide is payment
    assert guide.withdrawal_option == "2"
    assert not hasattr(guide, "__dict__")
    assert guide.payment_option == ""
    assert guide.due_date is None
    with pytest.raises(FrozenInstanceError):
        guide.withdrawal_option = "1"


def test_account_payment_defaults_bb_conventional_b_to_false(remittance):
    assert remittance.payments[0].bb_conventional_b is False


def test_itau_invoice_models_are_public_frozen_and_accepted_in_remittance(remittance):
    invoice = ItauInvoice(
        "FAT-2026-42", date(2026, 12, 20), Decimal("100.00"),
        Decimal("1.00"), Decimal("0.65"), Decimal("1.50"), Decimal("2.00"), Decimal("3.00"),
        Decimal("4.00"), Decimal("5.00"), Decimal("6.00"), Decimal("7.00"), Decimal("8.00"), Decimal("9.00"),
    )
    payment = ItauInvoicePayment(remittance.payments[0], (invoice,))

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert "ItauInvoice" in pagfor.__all__ and "ItauInvoicePayment" in pagfor.__all__
    assert ItauInvoicePayment in get_args(payment_types)
    assert payment.payment is remittance.payments[0] and payment.invoices == (invoice,)
    assert invoice.other_additions == Decimal("9.00")
    assert not hasattr(invoice, "__dict__") and not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        invoice.nominal_amount = Decimal("90.00")
    with pytest.raises(FrozenInstanceError):
        payment.invoices = ()


def test_itau_salary_card_model_is_public_frozen_and_accepted_in_remittance(remittance):
    payment = ItauSalaryCardPayment(remittance.payments[0])

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert "ItauSalaryCardPayment" in pagfor.__all__
    assert ItauSalaryCardPayment in get_args(payment_types)
    assert payment.payment is remittance.payments[0]
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.payment = remittance.payments[1]


def test_itau_payroll_model_is_public_frozen_and_accepted_in_remittance(remittance):
    payment = ItauPayrollPayment(remittance.payments[0])

    payment_types, _ = get_args(get_type_hints(PaymentRemittance)["payments"])
    assert "ItauPayrollPayment" in pagfor.__all__
    assert ItauPayrollPayment in get_args(payment_types)
    assert payment.payment is remittance.payments[0]
    assert not hasattr(payment, "__dict__")
    with pytest.raises(FrozenInstanceError):
        payment.payment = remittance.payments[1]
