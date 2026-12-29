from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, localcontext
from unittest.mock import patch

import pytest
import pagfor.bradesco as bradesco

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, BradescoRetentionPayment, BradescoScheduleInstruction,
    BradescoSegment5, BradescoSegment5Payment,
    Cnab240Retention, Company,
    ConcessionPayment, DarfPayment, DarfSimplesPayment, FGTSPayment, GareSpPayment, GpsPayment, IdentifiedParty,
    PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company(
        "Serviços do Ceará", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    beneficiary = Beneficiary("Comércio Azul", "01234567890", BankAccount("237", "12", "3", "456", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "NF-a01", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance, **options):
    from pagfor import BradescoPagForGenerator

    return BradescoPagForGenerator().generate(remittance, **options)


@pytest.fixture
def segment5():
    return BradescoSegment5(
        debit_list="123", debit_time="091530", entry_code=100, statement_second_line=200,
        company_usage="uso empresa", document_type=1, document_number="NF-123", document_series="A",
        document_issue_date=date(2026, 12, 1),
    )


def test_segment5_serializes_bradesco_common_fields_at_every_contract_offset(remittance, segment5):
    """Catches a field shifted, numeric padding bug, or blank judicial account tail."""
    payment, = remittance.payments
    wrapped = BradescoSegment5Payment(payment, segment5)

    line = bradesco._segment_5(wrapped.segment_5, 3, payment, "01")

    assert len(line) == 240
    assert line[:17] == "23700013000035   "
    assert line[17:26] == "000000123"
    assert line[26:32] == "091530"
    assert line[32:42] == "0010000200"
    assert line[42:92] == "uso empresa".ljust(50)
    assert line[92:95] == "001"
    assert line[95:110] == "NF-123".ljust(15)
    assert line[110:112] == "A "
    assert line[112:127] == " " * 15
    assert line[127:135] == "01122026"
    assert line[135:190] == " " * 55
    assert line[190:205] == "0" * 15
    assert line[205:] == " " * 35


def test_segment5_serializes_ted_judicial_tail_only_for_00100(remittance, segment5):
    """Catches judicial data in a normal transfer or a malformed TED judicial tail."""
    payment, = remittance.payments
    ted = replace(
        payment,
        beneficiary=replace(payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="341")),
        transfer_method="TED", clearing_house_code="018", transfer_code="00100",
    )
    judicial = replace(
        segment5, judicial_claimant_name="Ana Judicial", judicial_process_number="PROC-2026-1",
        judicial_pis_pasep="123",
    )

    line = bradesco._segment_5(judicial, 3, ted, "03")

    assert line[135:165] == "ANA JUDICIAL".ljust(30)
    assert line[165:190] == "PROC-2026-1".ljust(25)
    assert line[190:205] == "000000000000123"
    assert line[205:] == " " * 35


@pytest.mark.parametrize(("changes", "field"), [
    ({}, "segment_5"),
    ({"debit_list": "A"}, "debit_list"),
    ({"debit_time": "246000"}, "debit_time"),
    ({"entry_code": 100000}, "entry_code"),
    ({"statement_second_line": -1}, "statement_second_line"),
    ({"document_type": 6}, "document_type"),
    ({"document_number": "X" * 16}, "document_number"),
    ({"document_series": "ABC"}, "document_series"),
    ({"document_issue_date": "01122026"}, "document_issue_date"),
    ({"judicial_pis_pasep": "ABC"}, "judicial_pis_pasep"),
])
def test_segment5_rejects_invalid_common_fields(remittance, segment5, changes, field):
    """Catches acceptance of a value that cannot occupy its contract field."""
    payment, = remittance.payments
    detail = BradescoSegment5() if not changes else replace(segment5, **changes)

    with pytest.raises(bradesco._InvalidField) as error:
        bradesco._segment_5(detail, 3, payment, "01")

    assert error.value.field == field


def test_segment5_rejects_judicial_fields_outside_ted_judicial(remittance, segment5):
    """Catches a judicial claimant leaking into an ordinary account payment."""
    payment, = remittance.payments
    detail = replace(segment5, judicial_claimant_name="Ana Judicial")

    with pytest.raises(bradesco._InvalidField) as error:
        bradesco._segment_5(detail, 3, payment, "01")

    assert error.value.field == "judicial_claimant_name"


@pytest.fixture
def retention():
    return Cnab240Retention(
        income_tax=Decimal("1.23"),
        service_tax=Decimal("4.56"),
        financial_operations_tax=Decimal("7.89"),
        other_deductions=Decimal("10.11"),
        other_additions=Decimal("12.13"),
        substitute_account=BankAccount("237", "321", "Z", "654", "Y", "X"),
        social_security=Decimal("14.15"),
        payment_account="CRED-001",
    )


def test_retention_payment_writes_bradesco_a_b_c_and_physical_trailers(remittance, retention):
    """Catches missing C, a source-style duplicate sequence, or C in the financial total."""
    payment, = remittance.payments
    wrapped = BradescoRetentionPayment(payment, (retention,))

    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2001045 "
    assert [record[8:14] for record in (a, b, c)] == ["00001A", "00002B", "00003C"]
    assert c == (
        "2370001300003C" + " " * 3
        + "000000000000123"
        + "000000000000456"
        + "000000000000789"
        + "000000000001011"
        + "000000000001213"
        + "00321Z000000000654YX"
        + "000000000001415"
        + "CRED-001".ljust(20)
        + " " * 93
    )
    assert subtotal[17:41] == "000005000000000000012345"
    assert trailer[17:29] == "000001000007"


def test_retention_payment_keeps_multiple_c_and_simple_account_in_one_physical_sequence(remittance, retention):
    """Catches C records changing the order, sequence, or total of the following account."""
    payment, = remittance.payments
    wrapped = BradescoRetentionPayment(payment, (retention, replace(retention, payment_account="CRED-002")))
    simple = replace(payment, reference="NF-a02", amount=Decimal("1.00"))

    result = generate(replace(remittance, payments=(wrapped, simple)))

    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in details] == [
        "00001A", "00002B", "00003C", "00004C", "00005A", "00006B",
    ]
    assert details[3][127:147] == "CRED-002".ljust(20)
    assert details[4][73:93] == "NF-a02".ljust(20)
    assert subtotal[17:41] == "000008000000000000012445"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize(("wrapped", "field", "reference"), [
    (lambda payment, retention: BradescoRetentionPayment(payment, ()), "retentions", "NF-a01"),
    (lambda _payment, retention: BradescoRetentionPayment(None, (retention,)), "payment", None),
    (
        lambda payment, retention: BradescoRetentionPayment(
            payment, (replace(retention, income_tax=Decimal("0.001")),),
        ),
        "retention.income_tax",
        "NF-a01",
    ),
    (lambda payment, _retention: BradescoRetentionPayment(payment, (object(),)), "retentions", "NF-a01"),
])
def test_retention_payment_rejects_invalid_wrapper_atomically(remittance, retention, wrapped, field, reference):
    """Catches partial remittances from malformed wrappers or malformed C values."""
    payment, = remittance.payments

    result = generate(replace(remittance, payments=(wrapped(payment, retention),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_retention_payment_rejects_maintenance_wrapper_atomically(remittance, retention):
    """Catches maintenance silently discarding the extra C record."""
    payment, = remittance.payments
    wrapped = BradescoRetentionPayment(payment, (retention,))
    instruction = BradescoScheduleInstruction(wrapped, "RET-C-001", "cancel")

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.content is None
    assert result.errors[0].field == "original_payment"


def test_retention_payment_stays_separate_from_pix(remittance, retention, pix):
    """Catches a C wrapper silently sharing an account lot with Pix."""
    payment, = remittance.payments
    wrapped = BradescoRetentionPayment(payment, (retention,))

    result = generate(replace(remittance, payments=(wrapped, pix)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", pix.reference)]


def test_retention_payment_checks_physical_detail_limit_before_formatting(remittance, retention, monkeypatch):
    """Catches a limit failure after headers or company data have already been formatted."""
    payment, = remittance.payments
    wrapped = BradescoRetentionPayment(payment, (retention,))

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 2, raising=False)
    monkeypatch.setattr(bradesco, "_company_fields", unexpected_company_fields)
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", payment.reference)]


def test_segment5_follows_all_account_complements_and_preserves_financial_total(remittance, retention, segment5):
    """Catches 5 before C, duplicate financial total, or a skipped physical sequence."""
    payment, = remittance.payments
    wrapped = BradescoSegment5Payment(BradescoRetentionPayment(payment, (retention,)), segment5)

    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    _, batch, a, b, c, five, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2001045 "
    assert [record[8:14] for record in (a, b, c, five)] == ["00001A", "00002B", "00003C", "000045"]
    assert five[17:26] == "000000123" and five[135:205] == " " * 55 + "0" * 15
    assert subtotal[17:41] == "000006000000000000012345"
    assert trailer[17:29] == "000001000008"


def test_segment5_retention_checks_combined_physical_detail_limit_before_formatting(
    remittance, retention, segment5, monkeypatch,
):
    """Catches an A/B/C/5 combination crossing the physical limit before formatting starts."""
    payment, = remittance.payments
    wrapped = BradescoSegment5Payment(BradescoRetentionPayment(payment, (retention,)), segment5)

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 3, raising=False)
    monkeypatch.setattr(bradesco, "_company_fields", unexpected_company_fields)
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", payment.reference)]


@pytest.mark.parametrize("dda,linked", [(False, True), (True, False)])
def test_segment5_follows_j53_for_external_boleto_with_dda(remittance, boleto, segment5, dda, linked):
    """Catches 5 before J53 or a DDA wrapper rejected before generating the external boleto."""
    external_boleto = replace(
        boleto, barcode="341" + boleto.barcode[3:], dda_linked=linked,
        payer=IdentifiedParty("Agregador", "12345678901"),
    )
    wrapped = BradescoSegment5Payment(external_boleto, segment5)

    result = generate(replace(remittance, payments=(wrapped,)), dda=dda)

    assert result.errors == ()
    _, batch, j, j52, j53, five, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2031040 "
    assert (j[13:17], j52[13:19], j53[13:19], five[13:17]) == ("J000", "J 0052", "J 0053", "5   ")
    assert [record[8:13] for record in (j, j52, j53, five)] == ["00001", "00002", "00003", "00004"]
    assert five[135:] == " " * 105
    assert subtotal[17:41] == "000006000000000000001685"
    assert trailer[17:29] == "000001000008"


def test_segment5_follows_j52_without_dda_for_external_boleto(remittance, boleto, segment5):
    """Catches an unnecessary J53 or missing 5 in the non-DDA external boleto path."""
    external_boleto = replace(boleto, barcode="341" + boleto.barcode[3:], dda_linked=False)
    wrapped = BradescoSegment5Payment(external_boleto, segment5)

    result = generate(replace(remittance, payments=(wrapped,)), dda=False)

    assert result.errors == ()
    _, batch, j, j52, five, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2031040 "
    assert (j[13:17], j52[13:19], five[13:17]) == ("J000", "J 0052", "5   ")
    assert [record[8:13] for record in (j, j52, five)] == ["00001", "00002", "00003"]
    assert five[135:] == " " * 105
    assert subtotal[17:41] == "000005000000000000001685"
    assert trailer[17:29] == "000001000007"


def test_segment5_counts_global_and_inline_dda_only_once(remittance, boleto, segment5, monkeypatch):
    """Catches counting two J53 records when both existing DDA flags request the same one."""
    external_boleto = replace(boleto, barcode="341" + boleto.barcode[3:], dda_linked=True)
    wrapped = BradescoSegment5Payment(external_boleto, segment5)

    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 4, raising=False)
    result = generate(replace(remittance, payments=(wrapped,)), dda=True)

    assert result.errors == ()
    j, j52, j53, five = result.content.decode("ascii").splitlines()[2:6]
    assert (j[13:17], j52[13:19], j53[13:19], five[13:17]) == ("J000", "J 0052", "J 0053", "5   ")


@pytest.mark.parametrize("kind", ["pix", "maintenance"])
def test_segment5_rejects_unsupported_parent_payment_atomically(
    remittance, segment5, pix, kind,
):
    """Catches a wrapper silently enabling a form for which ACBr has no valid 240-byte 5 record."""
    account, = remittance.payments
    payment = {
        "pix": pix,
        "maintenance": BradescoScheduleInstruction(account, "RET-5-01", "cancel"),
    }[kind]
    wrapped = BradescoSegment5Payment(payment, segment5)

    result = generate(replace(remittance, payments=(wrapped,)))

    reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payment", reference)]


def test_segment5_checks_physical_detail_limit_before_formatting_company(remittance, segment5, monkeypatch):
    """Catches a 5 record overflowing the five-position sequence after header formatting starts."""
    payment, = remittance.payments
    wrapped = BradescoSegment5Payment(payment, segment5)

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 2, raising=False)
    monkeypatch.setattr(bradesco, "_company_fields", unexpected_company_fields)
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", payment.reference)]


@pytest.mark.parametrize("kind,form,date_start,number_start", [
    ("account", "01", 93, 134), ("TED", "03", 93, 134), ("DOC", "03", 93, 134), ("same_ted", "43", 93, 134),
    ("own", "30", 144, 202), ("other", "31", 144, 202),
])
def test_schedule_commands_preserve_original_primary_and_total(remittance, boleto, kind, form, date_start, number_start):
    from pagfor import BradescoScheduleInstruction

    original = remittance.payments[0]
    if kind in ("TED", "DOC"):
        original = external(original, kind)
    elif kind == "same_ted":
        original = external(original, "TED")
        original = replace(original, beneficiary=replace(original.beneficiary, tax_id=remittance.company.tax_id))
    elif kind in ("own", "other"):
        original = replace(boleto, our_number="", barcode=("237" if kind == "own" else "341") + boleto.barcode[3:])
    inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()
    cancel = BradescoScheduleInstruction(original, "000Ab-7", "cancel")
    change = BradescoScheduleInstruction(original, "000Ab-8", "reschedule", date(2027, 1, 4))
    result = generate(replace(remittance, payments=(cancel, change)))
    assert not result.errors
    header, batch, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header == inclusion[0] and batch == inclusion[1] and batch[11:13] == form
    for record, command, movement, sequence in ((first, cancel, "999", "00001"), (second, change, "519", "00002")):
        expected = list(inclusion[2])
        expected[8:13] = sequence
        expected[14:17] = movement
        expected[number_start:number_start + 20] = command.our_number.ljust(20)
        if command.new_payment_date:
            expected[date_start:date_start + 8] = "04012027"
        assert record == "".join(expected) and len(record) == 240
    assert subtotal[17:23] == "000004" and int(subtotal[23:41]) == 2 * int(inclusion[-2][23:41])
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("kind,form,number_start", [
    ("account", "01", 134), ("TED", "03", 134), ("DOC", "03", 134), ("same_ted", "43", 134),
    ("own", "30", 202), ("other", "31", 202),
])
@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511")])
def test_schedule_block_and_unblock_preserve_a_or_j_primary_and_total(
    remittance, boleto, kind, form, number_start, action, movement,
):
    """Catches any mutation outside the documented 510/511 maintenance fields."""
    original = remittance.payments[0]
    if kind in ("TED", "DOC"):
        original = external(original, kind)
    elif kind == "same_ted":
        original = external(original, "TED")
        original = replace(original, beneficiary=replace(original.beneficiary, tax_id=remittance.company.tax_id))
    elif kind in ("own", "other"):
        original = replace(boleto, our_number="", barcode=("237" if kind == "own" else "341") + boleto.barcode[3:])
    inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()
    instruction = BradescoScheduleInstruction(original, f"RET-{action}", action)

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    expected = list(inclusion[2])
    expected[8:13] = "00001"
    expected[14:17] = movement
    expected[number_start:number_start + 20] = instruction.our_number.ljust(20)
    assert header == inclusion[0] and batch == inclusion[1] and batch[11:13] == form
    assert detail == "".join(expected) and len(detail) == 240
    assert detail[17:number_start] == inclusion[2][17:number_start]
    assert detail[number_start + 20:] == inclusion[2][number_start + 20:]
    assert subtotal[17:23] == "000003" and int(subtotal[23:41]) == int(inclusion[-2][23:41])
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("action", ["block", "unblock"])
def test_schedule_block_and_unblock_reject_new_payment_date_atomically(remittance, action):
    instruction = BradescoScheduleInstruction(
        remittance.payments[0], "RET-SEM-DATA", action, date(2027, 1, 4),
    )

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("new_payment_date", "NF-a01")]


@pytest.mark.parametrize("action", ["block", "unblock"])
@pytest.mark.parametrize("fixture,field,expected_reference", [
    ("pix", "original_payment", None), ("gps", "action", "GPS-01"),
    ("concession", "action", "Conta-a01"), ("fgts", "original_payment", "FGTS-01"),
])
def test_schedule_block_and_unblock_reject_non_a_or_j_atomically(
    remittance, request, action, fixture, field, expected_reference,
):
    original = request.getfixturevalue(fixture)
    instruction = BradescoScheduleInstruction(original, "RET-FORA-AJ", action)

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, expected_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"our_number": ""}, "our_number"), ({"our_number": "0 00 "}, "our_number"),
    ({"our_number": "A" * 21}, "our_number"), ({"action": "release"}, "action"),
    ({"new_payment_date": date(2027, 1, 1)}, "new_payment_date"),
    ({"action": "reschedule"}, "new_payment_date"),
    ({"action": "reschedule", "new_payment_date": "2027-01-01"}, "new_payment_date"),
])
def test_schedule_rejects_invalid_instruction(remittance, changes, field):
    from pagfor import BradescoScheduleInstruction

    command = replace(BradescoScheduleInstruction(remittance.payments[0], "001", "cancel"), **changes)
    result = generate(replace(remittance, payments=(command,)))
    assert result.content is None and result.errors[0].field == field


def test_schedule_invalid_action_lists_all_supported_actions(remittance):
    command = BradescoScheduleInstruction(remittance.payments[0], "001", "release")

    result = generate(replace(remittance, payments=(command,)))

    assert result.content is None
    assert [(error.field, error.message) for error in result.errors] == [
        ("action", "Informe cancel, reschedule, block ou unblock."),
    ]


def test_schedule_rejects_ambiguous_or_unsupported_operations(remittance, boleto, pix):
    from pagfor import BradescoScheduleInstruction

    account = remittance.payments[0]
    cmd = BradescoScheduleInstruction(account, "001", "cancel")
    j = BradescoScheduleInstruction(boleto, boleto.our_number, "cancel")
    for payments, field in [
        ((cmd, replace(cmd, our_number="001 ")), "our_number"),
        ((account, cmd), "payments"), ((cmd, account), "payments"),
        ((cmd, j), "payments"), ((replace(j, our_number="002"),), "our_number"),
        ((replace(cmd, original_payment=external(account, "DOC")),
          replace(cmd, original_payment=external(account, "TED"), our_number="002")), "transfer_method"),
        ((replace(cmd, original_payment=pix),), "original_payment"),
        ((replace(j, original_payment=replace(boleto, pix_key="user@example.com")),), "original_payment"),
        ((replace(j, original_payment=replace(boleto, pix_txid="a")),), "original_payment"),
        ((replace(cmd, original_payment=None),), "original_payment"),
    ]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("fixture,tax_type,form", [
    ("gps", None, "17"), ("darf", None, "16"), ("darf_simples", None, "18"),
    ("gare_sp", "ICMS", "22"), ("gare_sp", "DR", "23"), ("gare_sp", "ITCMD", "24"),
])
def test_schedule_cancellation_preserves_n1_to_n4_tax_guide_and_uses_returned_our_number(
    remittance, request, fixture, tax_type, form,
):
    from pagfor import BradescoScheduleInstruction

    original = request.getfixturevalue(fixture)
    if tax_type is not None:
        original = replace(original, tax_type=tax_type)
    inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()
    instruction = BradescoScheduleInstruction(original, "RET-N-001", "cancel")
    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    expected = list(inclusion[2])
    expected[14:17] = "999"
    expected[37:57] = "RET-N-001".ljust(20)
    assert header == inclusion[0] and batch == inclusion[1]
    assert batch[:17] == "23700011C22" + form + "012 "
    assert detail == "".join(expected) and len(detail) == 240
    assert detail[17:37] == inclusion[2][17:37]
    assert detail[57:] == inclusion[2][57:]
    assert subtotal == inclusion[-2] and trailer == inclusion[-1]


@pytest.mark.parametrize("fixture", ["gps", "darf_simples", "gare_sp"])
def test_schedule_rejects_tax_reschedule_and_keeps_batch_atomic(remittance, request, fixture):
    from pagfor import BradescoScheduleInstruction

    original = request.getfixturevalue(fixture)
    reschedule = BradescoScheduleInstruction(original, "RET-N-001", "reschedule", date(2027, 1, 4))
    result = generate(replace(remittance, payments=(reschedule,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("action", original.payer_reference)


@pytest.mark.parametrize("fixture", ["darf_simples", "gare_sp"])
def test_schedule_rejects_empty_or_duplicate_returned_number_for_n3_n4_atomically(remittance, request, fixture):
    from pagfor import BradescoScheduleInstruction

    original = request.getfixturevalue(fixture)
    result = generate(replace(remittance, payments=(BradescoScheduleInstruction(original, "", "cancel"),)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", original.payer_reference)

    second = replace(original, payer_reference=original.payer_reference + "-02")
    result = generate(replace(remittance, payments=(
        BradescoScheduleInstruction(original, "RET-N-003", "cancel"),
        BradescoScheduleInstruction(second, "RET-N-003", "cancel"),
    )))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", second.payer_reference)


def test_schedule_cancellation_preserves_concession_and_uses_returned_our_number(remittance, concession):
    from pagfor import BradescoScheduleInstruction

    original = replace(concession, our_number="")
    inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()
    instruction = BradescoScheduleInstruction(original, "RET-O-001", "cancel")
    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    expected = list(inclusion[2])
    expected[14:17] = "999"
    expected[142:162] = "RET-O-001".ljust(20)
    assert header == inclusion[0] and batch == inclusion[1]
    assert batch[:17] == "23700011C2211012 "
    assert detail == "".join(expected) and len(detail) == 240
    assert detail[17:142] == inclusion[2][17:142]
    assert detail[162:] == inclusion[2][162:]
    assert subtotal == inclusion[-2] and trailer == inclusion[-1]


def test_schedule_rejects_non_cancel_or_ambiguous_concession_instruction_atomically(remittance, concession):
    from pagfor import BradescoScheduleInstruction

    reschedule = BradescoScheduleInstruction(concession, "RET-O-001", "reschedule", date(2027, 1, 4))
    result = generate(replace(remittance, payments=(reschedule,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("action", "Conta-a01")

    original = replace(concession, our_number="ORIGINAL-O")
    mismatch = BradescoScheduleInstruction(original, "RET-O-002", "cancel")
    result = generate(replace(remittance, payments=(mismatch,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", "Conta-a01")

    second = replace(concession, payer_reference="Conta-b02")
    result = generate(replace(remittance, payments=(
        BradescoScheduleInstruction(concession, "RET-O-003", "cancel"),
        BradescoScheduleInstruction(second, "RET-O-003", "cancel"),
    )))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", "Conta-b02")


@pytest.fixture
def pix(remittance):
    other = BankAccount("001", "34", "X", "765", "2", None, "01")
    return PixTransferPayment(Beneficiary("José", "01234567890", other), date(2026, 12, 15), Decimal("5.30"),
                              "Pedido42", "+14155552671", ispb="00000000")


@pytest.mark.parametrize("key,code,kind", [
    ("+14155552671", "01", "01"),
    ("Loja+Pix@Exemplo.com", "02", "02"),
    ("AABBCCDD-1122-3344-5566-778899AABBCC", "04", "03"),
])
def test_pix_full_destination_and_batch(remittance, pix, key, code, kind):
    account = replace(pix.beneficiary.bank_account, account_type=kind)
    first = replace(pix, beneficiary=replace(pix.beneficiary, bank_account=account), pix_key=key,
                    pix_txid="Ab1" * 11 + "X9", message="M" * 60, ispb="01234567")
    result = generate(replace(remittance, payments=(first, pix)))
    assert result.errors == ()
    *rows, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in rows)
    header, batch, a, b, a2, b2, subtotal, trailer = rows
    assert header[163:174] == "08901600PIX"
    assert batch[:17] == "23700011C2045045 " and batch[222:224] == "01"
    assert a[:43] == "2370001300001A00000900100034X0000000007652 "
    assert a[43:134] == "JOSE".ljust(30) + "Pedido42".ljust(20) + "15122026BRL" + "0" * 15 + "000000000000530"
    assert a[177:217] == "00001234567890" + "01234567" + kind + " " * 16
    assert b[:32] == "2370001300002B" + code + " " + "100001234567890"
    assert b[32:] == first.pix_txid + "M" * 60 + key.lower().ljust(99) + "00000001234567"
    assert a2[8:20] == "00003A000009" and b2[8:17] == "00004B01 "
    assert b2[32:127] == " " * 95 and b2[232:] == "00000000"
    assert subtotal[17:41] == "000006000000000000001060" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("tax_id,account_type,ispb,txid,message", [
    ("01234567890", "01", "00000000", None, ""),
    ("12345678000195", "03", "01234567", "Tx-42", "Mensagem Pix"),
])
def test_pix_document_key_writes_bradesco_a_and_b03(remittance, pix, tax_id, account_type, ispb, txid, message):
    payee = pix.beneficiary
    account = replace(payee.bank_account, account_type=account_type)
    payment = replace(
        pix, beneficiary=replace(payee, tax_id=tax_id, bank_account=account),
        pix_key=tax_id, pix_txid=txid, message=message, ispb=ispb,
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    registration = ("1" if len(tax_id) == 11 else "2") + tax_id.zfill(14)
    assert end == "" and all(len(line) == 240 for line in (header, batch, a, b, subtotal, trailer))
    assert header[163:174] == "08901600PIX"
    assert batch[:17] == "23700011C2045045 " and batch[222:224] == "01"
    assert a[177:191] == registration[1:]
    assert a[191:199] == ispb
    assert a[199:217] == account_type + " " * 16
    assert b[:17] == "2370001300002B03 "
    assert b[17:32] == registration
    assert b[32:67] == (txid or "").ljust(35)
    assert b[67:127] == message.ljust(60)
    assert b[127:226] == tax_id.ljust(99)
    assert b[226:232] == "000000" and b[232:240] == ispb
    assert subtotal[17:41] == "000004000000000000000530" and trailer[17:29] == "000001000006"


def test_pix_document_key_requires_matching_beneficiary_tax_id(remittance, pix):
    invalid = replace(pix, pix_key="52998224725")

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("pix_key", "Pedido42")]


@pytest.mark.parametrize("field,value,expected", [
    ("beneficiary", IdentifiedParty("José", "01234567890"), "bank_account"),
    ("ispb", None, "ispb"), ("ispb", "1234", "ispb"),
    ("pix_key", "52998224725", "pix_key"), ("pix_key", "cliente@local", "pix_key"),
    ("pix_txid", "x" * 36, "pix_txid"), ("message", "x" * 61, "message"),
])
def test_pix_full_destination_reports_invalid_payment(remittance, pix, field, value, expected):
    invalid = replace(pix, reference="incorreto", **{field: value})
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None and [(err.field, err.reference) for err in result.errors] == [(expected, "incorreto")]


def test_pix_by_email_validates_tax_id_before_zero_bank_code(remittance, pix):
    account = replace(pix.beneficiary.bank_account, bank_code="000")
    payee = replace(pix.beneficiary, tax_id="123", bank_account=account)
    payment = replace(pix, beneficiary=payee, pix_key="loja@exemplo.com")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "tax_id", "Pedido42")


@pytest.mark.parametrize("pix_key,kind", [("nome@example.com", "02"), (None, "05")])
def test_pix_transfer_preserves_alphanumeric_company_and_beneficiary_cnpj(remittance, pix, pix_key, kind):
    company_id, beneficiary_id = "12ABC34501DE35", "23DEF45602FG42"
    company = replace(remittance.company, tax_id=company_id)
    beneficiary = replace(pix.beneficiary, tax_id=beneficiary_id)
    payment = replace(pix, beneficiary=beneficiary, pix_key=pix_key)

    result = generate(replace(remittance, company=company, payments=(payment,)))

    assert result.errors == ()
    header, batch, a, b, _subtotal, _trailer = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "2" + company_id
    assert a[177:191] == beneficiary_id
    assert b[14:17] == kind + " "
    assert b[17:32] == "2" + beneficiary_id


def test_pix_transfer_alphanumeric_document_does_not_expand_document_key(remittance, pix):
    tax_id = "12ABC34501DE35"
    payment = replace(pix, beneficiary=replace(pix.beneficiary, tax_id=tax_id), pix_key=tax_id)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("pix_key", payment.reference)


def test_pix_transfer_alphanumeric_cnpj_in_multiple_batches(remittance, pix):
    from pagfor import BradescoPagForGenerator

    company = replace(remittance.company, tax_id="12ABC34501DE35")
    beneficiary = replace(pix.beneficiary, tax_id="23DEF45602FG42")
    first = replace(pix, beneficiary=beneficiary, pix_key="nome@example.com")
    second = replace(first, pix_key=None, reference="SEGUNDO")
    batches = tuple(replace(remittance, company=company, payments=(payment,)) for payment in (first, second))

    result = BradescoPagForGenerator().generate_batches(batches)

    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert [row[17:32] for row in records if row[13:14] == "B"] == ["223DEF45602FG42"] * 2


@pytest.mark.parametrize("field,value", [
    ("account_type", None), ("account_type", "99"), ("bank_code", "000"),
    ("branch_number", "0"), ("account_number", "0"),
])
def test_pix_full_destination_requires_bank_fields(remittance, pix, field, value):
    account = replace(pix.beneficiary.bank_account, **{field: value})
    invalid = replace(pix, beneficiary=replace(pix.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(invalid,)))
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("tax_id,kind,ispb,txid,message,registration", [
    ("01234567890", "01", "00000000", None, "", "100001234567890"),
    ("12345678000195", "02", "01234567", "Tx-42", "Pedido 42", "212345678000195"),
    ("01234567890", "03", "01234567", "aB1" * 11 + "Z9", "M" * 60, "100001234567890"),
])
def test_pix_banking_data_writes_bradesco_a_and_b05(
    remittance, pix, tax_id, kind, ispb, txid, message, registration,
):
    payee = pix.beneficiary
    account = replace(payee.bank_account, account_type=kind)
    payment = replace(
        pix, beneficiary=replace(payee, tax_id=tax_id, bank_account=account),
        pix_key=None, pix_txid=txid, message=message, ispb=ispb,
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, a, b, subtotal, trailer))
    assert header[163:174] == "08901600PIX"
    assert batch[:17] == "23700011C2045045 " and batch[222:224] == "01"
    assert a[:43] == "2370001300001A00000900100034X0000000007652 "
    assert a[177:191] == registration[1:]
    assert a[191:199] == ispb
    assert a[199:217] == kind + " " * 16
    assert b[:17] == "2370001300002B05 "
    assert b[17:32] == registration
    assert b[32:67] == (txid or "").ljust(35)
    assert b[67:127] == message.ljust(60)
    assert b[127:129] == kind
    assert b[129:226] == " " * 97
    assert b[226:232] == "000000"
    assert b[232:240] == ispb
    assert subtotal[17:41] == "000004000000000000000530"
    assert trailer[17:29] == "000001000006"


def test_pix_banking_data_shares_batch_with_keys(remittance, pix):
    email = replace(pix, pix_key="Loja+Pix@Exemplo.com")
    banking = replace(pix, pix_key=None, amount=Decimal("1.23"))
    random_key = replace(pix, pix_key="AABBCCDD-1122-3344-5566-778899AABBCC")

    result = generate(replace(remittance, payments=(email, banking, random_key)))

    assert result.errors == ()
    _, batch, a1, b1, a2, b2, a3, b3, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2045045 "
    assert [line[8:17] for line in (a1, b1, a2, b2, a3, b3)] == [
        "00001A000", "00002B02 ", "00003A000", "00004B05 ", "00005A000", "00006B04 ",
    ]
    assert subtotal[17:41] == "000008000000000000001183"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize("payment_changes,payee_changes,account_changes,field", [
    ({}, {"tax_id": "123"}, {}, "tax_id"),
    ({}, {"tax_id": "1234567800019A"}, {}, "tax_id"),
    ({"beneficiary": IdentifiedParty("Jose", "01234567890")}, {}, {}, "bank_account"),
    ({}, {}, {"account_type": None}, "account_type"),
    ({}, {}, {"account_type": "04"}, "account_type"),
    ({"ispb": None}, {}, {}, "ispb"),
    ({"ispb": "1234567"}, {}, {}, "ispb"),
    ({"ispb": "012345678"}, {}, {}, "ispb"),
    ({"ispb": "1234567A"}, {}, {}, "ispb"),
    ({"pix_txid": "T" * 36}, {}, {}, "pix_txid"),
    ({"message": "M" * 61}, {}, {}, "message"),
    ({"pix_key": ""}, {}, {}, "pix_key"),
    ({"pix_key": "52998224725"}, {"tax_id": "12345678000195"}, {}, "pix_key"),
])
def test_invalid_pix_banking_data_aborts_batch(remittance, pix, payment_changes, payee_changes, account_changes, field):
    account = replace(pix.beneficiary.bank_account, **account_changes)
    payee = replace(pix.beneficiary, bank_account=account, **payee_changes)
    changes = {"reference": "B05-erro", "pix_key": None, "beneficiary": payee, **payment_changes}
    invalid = replace(pix, **changes)

    result = generate(replace(remittance, payments=(pix, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "B05-erro")


def test_pix_needs_separate_batch(remittance, pix, boleto, concession):
    for other in (remittance.payments[0], boleto, concession):
        for payments in ((pix, other), (other, pix)):
            last = payments[-1]
            reference = last.reference if isinstance(last, (AccountPayment, PixTransferPayment)) else last.payer_reference
            result = generate(replace(remittance, payments=payments))
            assert result.content is None and [(err.field, err.reference) for err in result.errors] == [("payments", reference)]


@pytest.fixture
def concession():
    return ConcessionPayment(
        "846" + "0" * 41, "Água e Saneamento", date(2026, 12, 20), date(2026, 12, 18),
        Decimal("12.01"), "Conta-a01",
    )


def test_concession_serializes_one_segment_per_account(remittance, concession):
    second = replace(concession, payment_amount=Decimal("0.99"), our_number="bC-9")
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    header, batch, first_o, second_o, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, first_o, second_o, subtotal, trailer))
    assert header[163:166] == "089" and header[171:174] == "   "
    assert batch[:17] == "23700011C2211012 " and batch[222:224] == "01"
    assert first_o[:61] == "2370001300001O000" + concession.barcode
    assert first_o[61:91] == "AGUA E SANEAMENTO".ljust(30)
    assert first_o[91:122] == "2012202618122026000000000001201"
    assert first_o[122:] == "Conta-a01".ljust(20) + " " * 98
    assert second_o[8:17] == "00002O000" and second_o[142:162] == "bC-9".ljust(20)
    assert subtotal[17:41] == "000004000000000000001300"
    assert trailer[17:35] == "000001000006000000"


@pytest.mark.parametrize("change,field", [
    ({"barcode": "8" * 48}, "barcode"), ({"barcode": "1" * 44}, "barcode"),
    ({"payment_amount": Decimal("-0.01")}, "payment_amount"), ({"due_date": None}, "due_date"),
    ({"our_number": "X" * 21}, "our_number"),
])
def test_invalid_concession_reports_no_partial_file(remittance, concession, change, field):
    invalid = replace(concession, payer_reference="ref-erro", **change)
    result = generate(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "ref-erro")


def test_concession_must_be_in_its_own_batch(remittance, concession, boleto):
    for other, reference in [(remittance.payments[0], "NF-a01"), (boleto, "ref-a")]:
        for payments, expected in [((concession, other), reference), ((other, concession), "Conta-a01")]:
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            assert (result.errors[0].field, result.errors[0].reference) == ("payments", expected)


def test_concession_limit_depends_on_physical_record_count(remittance, concession):
    payments = (replace(concession, barcode=""),) + (concession,) * 99998
    result = generate(replace(remittance, payments=payments))
    assert result.errors[0].field == "barcode"
    result = generate(replace(remittance, payments=payments + (concession,)))
    assert result.content is None and result.errors[0].field == "payments"


def external(payment, method):
    account = replace(payment.beneficiary.bank_account, bank_code="001")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code="018" if method == "TED" else "700",
        transfer_code="00010" if method == "TED" else "07",
    )


def test_internal_credit_has_bradesco_headers_paired_details_and_exact_totals(remittance):
    first = remittance.payments[0]
    second = replace(first, reference="NF-b02", amount=Decimal("1.01"),
                     beneficiary=replace(first.beneficiary, tax_id="12345678000195"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, a1, b1, a2, b2, subtotal, trailer))
    assert header[:17] == "23700000" + " " * 9
    assert batch[:17] == "23700011C2001045 "
    for line in header, batch:
        assert line[17:32] == "201234567000189"
        assert line[32:52] == "Cv-123".ljust(20)
        assert line[52:72] == "00123X00000004567892"
        assert line[72:102] == "SERVICOS DO CEARA".ljust(30)
    assert header[102:132] == "BANCO BRADESCO S.A".ljust(30)
    assert header[142:166] == "110122026090302000007089"
    assert header[171:] == " " * 69
    assert batch[222:] == "01" + " " * 16
    assert a1[:43] == "2370001300001A000000237000123000000000456X "
    assert a1[43:73] == "COMERCIO AZUL".ljust(30)
    assert a1[73:93] == "NF-a01".ljust(20)
    assert a1[93:134] == "15122026BRL" + "0" * 15 + "000000000012345"
    assert a1[217:] == " " * 12 + "0" + " " * 10
    assert a2[:14] == "2370001300003A"
    assert b1[:32] == "2370001300002B   100001234567890"
    assert b2[:32] == "2370001300004B   212345678000195"
    assert b1[32:67] == " " * 30 + "00000"
    assert b1[210:] == " " * 15 + "0000000" + " " * 8
    assert subtotal[:41] == "23700015" + " " * 9 + "000006000000000000012446"
    assert subtotal[41:] == "0" * 24 + " " * 175
    assert trailer[:35] == "23799999" + " " * 9 + "000001000008000000"


def test_bradesco_savings_credit_uses_form_05_with_paired_details_and_totals(remittance):
    """Catches a savings account emitted as ordinary form 01."""
    original, = remittance.payments
    first = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    second = replace(first, reference="NF-p02", amount=Decimal("1.01"), beneficiary=replace(
        first.beneficiary, tax_id="12345678000195",
    ))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, a1, b1, a2, b2, subtotal, trailer))
    assert batch[:17] == "23700011C2005045 "
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert a1[17:23] == "000237" and a1[217:224] == " " * 7
    assert subtotal[17:41] == "000006000000000000012446"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("route", ["external", "doc"])
def test_bradesco_savings_credit_rejects_external_and_transfer_routes(remittance, route):
    """Catches savings leaking into form 01 or 03 outside the internal route."""
    original, = remittance.payments
    account = replace(original.beneficiary.bank_account, account_type="03")
    savings = replace(original, beneficiary=replace(original.beneficiary, bank_account=account))
    if route == "external":
        savings = replace(savings, beneficiary=replace(
            savings.beneficiary, bank_account=replace(account, bank_code="001"),
        ))
    else:
        savings = replace(
            savings,
            beneficiary=replace(savings.beneficiary, bank_account=replace(account, bank_code="001")),
            transfer_method=route.upper(), clearing_house_code="018" if route == "ted" else "700",
            transfer_code="00010" if route == "ted" else "07",
        )

    result = generate(replace(remittance, payments=(savings,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("account_type", original.reference)]


def test_bradesco_savings_credit_rejects_mixed_form_and_segment_5(remittance, segment5):
    """Catches a form 01/05 batch or unsupported complement for savings."""
    current, = remittance.payments
    savings = replace(current, reference="NF-p02", beneficiary=replace(
        current.beneficiary, bank_account=replace(current.beneficiary.bank_account, account_type="03"),
    ))
    mixed = generate(replace(remittance, payments=(current, savings)))
    with_segment_5 = generate(replace(remittance, payments=(BradescoSegment5Payment(savings, segment5),)))

    assert mixed.content is None
    assert [(error.field, error.reference) for error in mixed.errors] == [("account_type", savings.reference)]
    assert [(error.field, error.reference) for error in with_segment_5.errors] == [("payment", savings.reference)]


@pytest.mark.parametrize("action,movement", [("cancel", "999"), ("reschedule", "519"),
                                            ("block", "510"), ("unblock", "511")])
def test_bradesco_savings_schedule_instructions_preserve_primary_fields(remittance, action, movement):
    original, = remittance.payments
    savings = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    inclusion = generate(replace(remittance, payments=(savings,))).content.decode("ascii").splitlines()
    new_date = date(2027, 1, 4) if action == "reschedule" else None
    instruction = BradescoScheduleInstruction(savings, "POUP-01", action, new_date)

    result = generate(replace(remittance, payments=(instruction,)))

    assert not result.errors
    _header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2005045"
    assert detail[8:17] == "00001A" + movement
    assert detail[17:93] == inclusion[2][17:93]
    assert detail[93:101] == ("04012027" if new_date else inclusion[2][93:101])
    assert detail[101:134] == inclusion[2][101:134]
    assert detail[134:154] == "POUP-01".ljust(20)
    assert detail[154:] == inclusion[2][154:]
    assert subtotal[17:41] == "000003000000000000012345"
    assert trailer[17:29] == "000001000005"


def test_bradesco_savings_credit_rejects_retention_complement(remittance, retention):
    """Catches a Segment C being emitted with the unconfirmed form 05."""
    current, = remittance.payments
    savings = replace(current, beneficiary=replace(
        current.beneficiary, bank_account=replace(current.beneficiary.bank_account, account_type="03"),
    ))

    result = generate(replace(remittance, payments=(BradescoRetentionPayment(savings, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("retentions", savings.reference)]


@pytest.mark.parametrize("account_type", [None, "01"])
def test_bradesco_current_account_bytes_are_unchanged_by_savings_support(remittance, account_type):
    """Catches form 05 selection affecting default or explicit current accounts."""
    original, = remittance.payments
    explicit = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type=account_type),
    ))

    baseline = generate(remittance)
    result = generate(replace(remittance, payments=(explicit,)))

    assert baseline.errors == result.errors == ()
    assert result.content == baseline.content


@pytest.mark.parametrize("method,expected", [("TED", "  00010"), ("DOC", "07     ")])
def test_external_transfer_encodes_clearing_house_bank_and_purpose(remittance, method, expected):
    payment = external(remittance.payments[0], method)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert lines[1][9:16] == "2003045"
    assert lines[2][17:23] == payment.clearing_house_code + "001"
    assert lines[2][217:224] == expected
    assert lines[3][13:32] == "B   100001234567890"
    assert lines[4][17:23] == "000004"
    assert lines[5][23:29] == "000006"


@pytest.mark.parametrize("account_type", [None, "01"])
def test_ted_same_owner_uses_form_43_and_current_account_complement(remittance, account_type):
    """Catches a same-owner TED falling back to ordinary form 03 or blank P013."""
    original, = remittance.payments
    payment = external(original, "TED")
    payment = replace(payment, beneficiary=replace(
        payment.beneficiary,
        tax_id=remittance.company.tax_id,
        bank_account=replace(payment.beneficiary.bank_account, account_type=account_type),
    ))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, a, b, subtotal, trailer))
    assert batch[:17] == "23700011C2043045 "
    assert a[17:23] == "018001"
    assert a[217:226] == "  00010CC"
    assert b[:32] == "2370001300002B   201234567000189"
    assert subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


def test_ted_other_owner_keeps_form_03_and_current_account_complement(remittance):
    """Catches form 43 selection from transfer data instead of normalized ownership."""
    payment = external(remittance.payments[0], "TED")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _header, batch, a, _b, _subtotal, _trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert batch[:17] == "23700011C2003045 "
    assert a[217:226] == "  00010CC"


def test_ted_same_owner_rejects_unsupported_complements(remittance, retention, segment5):
    """Catches unconfirmed C or 5 records leaking into form 43."""
    original, = remittance.payments
    payment = external(original, "TED")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=remittance.company.tax_id))

    retention_result = generate(replace(
        remittance, payments=(BradescoRetentionPayment(payment, (retention,)),),
    ))
    segment_5_result = generate(replace(
        remittance, payments=(BradescoSegment5Payment(payment, segment5),),
    ))
    assert retention_result.content is None
    assert [(error.field, error.reference) for error in retention_result.errors] == [("retentions", payment.reference)]
    assert segment_5_result.content is None
    assert [(error.field, error.reference) for error in segment_5_result.errors] == [("payment", payment.reference)]


@pytest.mark.parametrize("account_type,ispb,field", [
    ("02", None, "account_type"), ("99", None, "account_type"), (None, "12345678", "ispb"),
])
def test_ted_same_owner_requires_compe_current_account_without_ispb(remittance, account_type, ispb, field):
    """Catches form 43 being emitted through an unconfirmed destination profile."""
    original, = remittance.payments
    payment = external(original, "TED")
    payment = replace(payment, ispb=ispb, beneficiary=replace(
        payment.beneficiary,
        tax_id=remittance.company.tax_id,
        bank_account=replace(payment.beneficiary.bank_account, account_type=account_type),
    ))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, payment.reference)]


def test_ted_same_owner_rejects_zero_destination_bank(remittance):
    """Catches form 43 using the non-COMPE destination code that its return rejects."""
    payment = external(remittance.payments[0], "TED")
    payment = replace(payment, beneficiary=replace(
        payment.beneficiary,
        tax_id=remittance.company.tax_id,
        bank_account=replace(payment.beneficiary.bank_account, bank_code="000"),
    ))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("bank_code", payment.reference)]


@pytest.mark.parametrize("same_owner_first", [True, False])
def test_ted_same_owner_and_other_owner_require_distinct_batches(remittance, same_owner_first):
    """Catches a C/20/43 lot silently mixing the ordinary C/20/03 TED route."""
    same_owner = external(remittance.payments[0], "TED")
    same_owner = replace(same_owner, beneficiary=replace(same_owner.beneficiary, tax_id=remittance.company.tax_id))
    other_owner = replace(external(remittance.payments[0], "TED"), reference="TED-OUTRO")

    payments = (same_owner, other_owner) if same_owner_first else (other_owner, same_owner)
    rejected = other_owner if same_owner_first else same_owner
    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("transfer_method", rejected.reference)]


@pytest.mark.parametrize("method", [None, "DOC"])
def test_mixed_modalities_fail_atomically(remittance, method):
    first = remittance.payments[0]
    if method:
        first = external(first, method)
    second = replace(external(first, "TED"), reference="outro")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("transfer_method", "outro")


@pytest.mark.parametrize("method,changes,field", [
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"transfer_method": "TED"}, "transfer_method"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("DOC", {"transfer_code": "00010"}, "transfer_code"),
    ("TED", {"amount": Decimal("0.001")}, "amount"),
])
def test_invalid_detail_reports_field_and_reference(remittance, method, changes, field):
    first = remittance.payments[0]
    payment = external(first, method) if method else first
    result = generate(replace(remittance, payments=(replace(payment, **changes),)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "NF-a01")


def test_rejects_bb_origin_and_unsupported_test_mode(remittance):
    account = replace(remittance.company.bank_account, bank_code="001")
    for invalid, field in [
        (replace(remittance, company=replace(remittance.company, bank_account=account)), "bank_code"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, sequence=0), "sequence"),
        (None, "remittance"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field


@pytest.fixture
def boleto():
    return BoletoPayment(
        "2379" + "1" * 40, "Indústria Azul", date(2026, 12, 20), Decimal("18.50"),
        Decimal("2.00"), Decimal("0.35"), date(2026, 12, 16), Decimal("16.85"), "ref-a",
        "brA-123", IdentifiedParty("Pagador", "01234567000189"), IdentifiedParty("Beneficiário", "01234567890"),
    )


@pytest.mark.parametrize("global_dda", [False, True])
def test_dda_boleto_details_and_totals(remittance, boleto, global_dda):
    linked = replace(boleto, dda_linked=True, payer=IdentifiedParty("Agregador", "12345678901"))
    ordinary = replace(boleto, payer_reference="ref-2")
    result = generate(replace(remittance, payments=(linked, ordinary)), dda=global_dda)
    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(record) == 240 for record in details)
    assert [record[8:13] for record in details] == [f"{i:05d}" for i in range(1, len(details) + 1)]
    assert [record[13:17] for record in details] == ["J000", "J 00", "J 00", "J000", "J 00"] + ["J 00"] * global_dda
    assert details[1][17:19] == details[4][17:19] == "52"
    assert details[2] == (
        "2370001300003J 0053" + "2001234567000189" + "SERVICOS DO CEARA".ljust(40)
        + "1000012345678901" + "AGREGADOR".ljust(40) + " " * 109
    )
    if global_dda:
        assert details[5][13:19] == "J 0053" and details[5][75:131] == details[4][19:75]
    assert int(subtotal[17:23]) == len(details) + 2
    assert int(subtotal[23:41]) == 3370
    assert int(trailer[23:29]) == len(details) + 4


@pytest.mark.parametrize("global_dda,field", [(False, "dda_linked"), (True, "dda")])
def test_dda_rejects_qr(remittance, boleto, global_dda, field):
    qr = replace(boleto, pix_key="chave@example.com", pix_txid="Tx1", dda_linked=not global_dda)
    result = generate(replace(remittance, payments=(qr,)), dda=global_dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, qr.payer_reference)


def test_dda_rejects_non_boleto_and_non_boolean(remittance, boleto):
    account = generate(remittance, dda=True)
    assert account.content is None and account.errors[0].field == "payments"
    batch = replace(remittance, payments=(boleto,))
    invalid_global = generate(batch, dda=1)
    assert invalid_global.content is None and invalid_global.errors[0].field == "dda"
    invalid = replace(boleto, dda_linked=1, payer_reference="ref-2")
    result = generate(replace(batch, payments=(boleto, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("dda_linked", "ref-2")


@pytest.mark.parametrize("global_dda,flag,field", [(True, False, "dda"), (False, True, "dda_linked"), (False, 0, "dda_linked")])
def test_schedule_rejects_dda(remittance, boleto, global_dda, flag, field):
    original = replace(boleto, our_number="", dda_linked=flag)
    instruction = BradescoScheduleInstruction(original, "RET1", "cancel")
    result = generate(replace(remittance, payments=(instruction,)), dda=global_dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", field)
    assert "DDA" in error.message
    if not global_dda:
        assert error.reference == original.payer_reference


@pytest.mark.parametrize("invalid_flag", [True, 0])
def test_schedule_validates_second_dda_before_serializing_first(remittance, boleto, invalid_flag):
    from pagfor import bradesco

    valid = replace(boleto, our_number="")
    invalid = replace(valid, payer_reference="REF-2", dda_linked=invalid_flag)
    instructions = (
        BradescoScheduleInstruction(valid, "RET1", "cancel"),
        BradescoScheduleInstruction(invalid, "RET2", "cancel"),
    )
    with patch.object(bradesco, "_bradesco_boleto", wraps=bradesco._bradesco_boleto) as serialize:
        result = generate(replace(remittance, payments=instructions))
    serialize.assert_not_called()
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "dda_linked", "REF-2")


@pytest.mark.parametrize("issuer,form", [("237", "30"), ("341", "31")])
def test_boleto_writes_j_and_j52_with_bradesco_headers_and_totals(remittance, boleto, issuer, form):
    first = replace(boleto, barcode=issuer + boleto.barcode[3:])
    second = replace(first, payer_reference="ref-b", our_number="", sacador_avalista=IdentifiedParty("João", "12345678901"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 8
    header, batch, j1, j52, j2, j52b, subtotal, trailer = records
    assert header[163:174] == "08901600   "
    assert batch[:17] == "23700011C20" + form + "040 "
    assert batch[222:] == " " * 18
    assert j1[:91] == "2370001300001J000" + first.barcode + "INDUSTRIA AZUL".ljust(30)
    assert j1[91:152] == "20122026" + "000000000001850000000000000200000000000000035" + "16122026"
    assert j1[152:] == "000000000001685" + "0" * 15 + "REF-A".ljust(20) + "brA-123".ljust(20) + "09" + " " * 16
    assert j52[:19] == "2370001300002J 0052"
    assert j52[19:131] == "2001234567000189" + "PAGADOR".ljust(40) + "1000001234567890" + "BENEFICIARIO".ljust(40)
    assert j52[131:] == "0" * 16 + " " * 93
    assert j2[8:14] == "00003J" and j2[202:222] == " " * 20
    assert j52b[8:19] == "00004J 0052"
    assert j52b[131:] == "1000012345678901" + "JOAO".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000003370"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("key,txid", [
    ("chave@example.com", None), ("loja/setor@example.com", None), ("+5511999999999", None),
    ("01234567890", None), ("123e4567-e89b-12d3-a456-426655440000", None),
    ("pix.example.com/cob/123", "TxId45"), ("https://pix.example.com/cob/123", "TxId45"),
    ("pix.example.xn--p1ai/cob/123", "TxId45"),
])
def test_qr_has_pix_header_and_j52_pix(remittance, boleto, key, txid):
    pix = replace(boleto, pix_key=key, pix_txid=txid)
    result = generate(replace(remittance, payments=(pix,)))
    assert result.errors == ()
    header, batch, j, j52, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[171:174] == "PIX" and batch[9:16] == "2047040" and batch[222:224] == "01"
    assert j[8:17] == "00001J000" and j52[8:19] == "00002J 0052"
    assert j52[131:] == key.ljust(79) + (txid or "").ljust(30)
    assert subtotal[17:41] == "000004000000000000001685" and trailer[23:29] == "000006"


@pytest.mark.parametrize("invalid,field", [
    ({"pix_txid": "SEMCHAVE"}, "pix_key"), ({"pix_key": "k" * 80}, "pix_key"),
    ({"pix_key": "pix.example.com/cobranca"}, "pix_txid"),
    ({"pix_key": "pix.example.com"}, "pix_key"),
    ({"pix_key": "k@example.com", "pix_txid": "A" * 31}, "pix_txid"),
    ({"pix_key": "k@example.com", "sacador_avalista": IdentifiedParty("Terceiro", "12345678901")}, "sacador_avalista"),
    ({"barcode": "2370" + "0" * 40}, "barcode"), ({"barcode": "3419" + "1" * 40}, "barcode"),
    ({"pix_key": "k@example.com"}, "barcode"), ({"payment_amount": Decimal("-1")}, "payment_amount"),
])
def test_invalid_or_mixed_boleto_is_atomic(remittance, boleto, invalid, field):
    second = replace(boleto, payer_reference="REF-b", **invalid)
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "REF-b")


@pytest.mark.parametrize("boleto_first", [False, True])
def test_mixed_account_boleto_is_atomic(remittance, boleto, boleto_first):
    account, = remittance.payments
    payments = (boleto, account) if boleto_first else (account, boleto)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (
        "payments", account.reference if boleto_first else boleto.payer_reference,
    )


@pytest.mark.parametrize("invalid_key", [
    "https://", "@", "texto arbitrario", "texto", "pix.example.com", "pix.example.com/",
    "pix.example.com/cob/1 2", "http://pix.example.com/abc", "https:///abc",
    "pix..example.com/p", "usuario@pix.example.com/cob/abc",
    "127.0.0.1/cob/abc", "999.999.999.999/cob/abc", "pix.example.123/cob/abc",
    "0x7f.0x0.0x0.0x1/cob/abc",
    "chave@.com", "pix.example.com/cob\\xyz",
])
def test_invalid_pix_address_rejects_entire_qr_batch(remittance, boleto, invalid_key):
    first = replace(boleto, pix_key="chave@example.com", pix_txid="ref1")
    second = replace(first, payer_reference="ref2", pix_key=invalid_key, pix_txid="ref2")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("pix_key", "ref2")


@pytest.fixture
def gps():
    return GpsPayment(
        "2100", "CNPJ", "12345678000195", "João Previdência", "112026", Decimal("120"), Decimal("2"),
        Decimal("1.45"), date(2026, 12, 18), "GPS-01", "",
    )


@pytest.fixture
def darf():
    return DarfPayment(
        "1708", "52998224725", "João Receita", date(2026, 11, 30), "0075", Decimal("99.01"), Decimal("2.03"),
        Decimal("0.04"), date(2026, 12, 20), date(2026, 12, 18), "DARF-01", "",
    )


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        "52998224725", "João Receita", date(2026, 11, 30), Decimal("100"), Decimal("1"),
        Decimal("1"), Decimal("0"), Decimal("0"), date(2026, 12, 18), "SIMPLES-01", "",
    )


@pytest.mark.parametrize("fixture,form,total,reference,name", [
    ("gps", "17", "000000000012345", "GPS-01", "JOAO PREVIDENCIA"),
    ("darf", "16", "000000000010108", "DARF-01", "JOAO RECEITA"),
])
def test_federal_tax_writes_one_n_in_the_multipag_layout(remittance, request, fixture, form, total, reference, name):
    payment = request.getfixturevalue(fixture)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    header, batch, detail, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[:8] == "23700000" and header[142] == "1"
    assert header[163:166] == "089" and header[171:174] == "   "
    assert batch[:17] == "23700011C22" + form + "012 "
    assert batch[17:102] == header[17:102] and batch[222:] == "01" + " " * 16
    assert detail[:17] == "2370001300001N000"
    assert detail[17:37] == reference.ljust(20) and detail[37:57] == " " * 20
    assert detail[57:87] == name.ljust(30)
    assert detail[87:110] == "18122026" + total
    assert detail[230:240] == " " * 10
    assert subtotal[:41] == "23700015" + " " * 9 + "000003000" + total
    assert subtotal[41:65] == "0" * 24 and subtotal[65:] == " " * 175
    assert trailer[:35] == "23799999" + " " * 9 + "000001000005000000"


def test_gps_n1_writes_identification_competence_and_cent_values(remittance, gps):
    second = replace(gps, contributor_type="CPF", contributor_id="52998224725", payer_reference="GPS-02",
                     competence="122026", tax_amount=Decimal("1.010"), other_entities_amount=Decimal("0"),
                     monetary_update_amount=Decimal("0"))
    with localcontext() as context:
        context.prec = 3
        result = generate(replace(remittance, payments=(gps, second)))
    assert result.errors == ()
    _, _, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert first[110:134] == "2100  011234567800019517"
    assert first[134:140] == "112026"
    assert first[140:155] == "000000000012000"
    assert first[155:170] == "000000000000200"
    assert first[170:185] == "000000000000145"
    assert first[185:230] == " " * 45
    assert second[8:17] == "00002N000"
    assert second[116:140] == "020005299822472517122026"
    assert second[155:185] == "0" * 30
    assert subtotal[17:41] == "000004000000000000012446"
    assert trailer[17:29] == "000001000006"


def test_darf_n2_writes_reference_amounts_and_due_date(remittance, darf):
    result = generate(replace(remittance, payments=(darf,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[110:134] == "1708  020005299822472516"
    assert detail[134:142] == "30112026"
    assert detail[142:159] == "00000000000000075"
    assert detail[159:174] == "000000000009901"
    assert detail[174:189] == "000000000000203"
    assert detail[189:204] == "000000000000004"
    assert detail[204:212] == "20122026"
    assert detail[212:230] == " " * 18


@pytest.mark.parametrize("fixture,field,value", [
    ("gps", "revenue_code", "210"), ("gps", "revenue_code", "210A"), ("gps", "revenue_code", "0000"),
    ("gps", "contributor_id", "12345678000194"), ("gps", "contributor_id", "01234567890"),
    ("gps", "contributor_type", "DESCONHECIDO"), ("gps", "competence", "132026"), ("gps", "competence", "120000"),
    ("gps", "payment_date", "18122026"), ("gps", "tax_amount", Decimal("0")),
    ("gps", "other_entities_amount", Decimal("1.001")), ("gps", "monetary_update_amount", Decimal("NaN")),
    ("gps", "our_number", "BANCO-001"), ("gps", "payer_reference", "x" * 21),
    ("darf", "revenue_code", "6106"), ("darf", "taxpayer_tax_id", "52998224726"),
    ("darf", "period", None), ("darf", "due_date", None), ("darf", "reference", "1" * 18),
    ("darf", "reference", "75A"),
    ("darf", "interest_amount", Decimal("-0.01")),
])
def test_invalid_federal_tax_rejects_whole_batch_with_payment_reference(remittance, request, fixture, field, value):
    first = request.getfixturevalue(fixture)
    changes = {"payer_reference": "segunda-guia", field: value}
    second = replace(first, **changes)
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, second.payer_reference)]


def test_darf_rejects_total_that_overflows_the_detail(remittance, darf):
    oversized = replace(darf, principal_amount=Decimal("9999999999999.99"))
    result = generate(replace(remittance, payments=(oversized,)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("total", "DARF-01")]


def test_darf_preserves_reference_zero(remittance, darf):
    result = generate(replace(remittance, payments=(replace(darf, reference="0"),)))
    assert result.errors == () and result.content.splitlines()[2][142:159] == b"0" * 17


def test_federal_tax_rejects_mixed_batches_in_both_orders(remittance, gps, darf, boleto, pix, concession):
    account, = remittance.payments
    for other in (darf, account, boleto, pix, concession):
        for first, second in ((gps, other), (other, gps)):
            reference = second.reference if isinstance(second, (AccountPayment, PixTransferPayment)) else second.payer_reference
            result = generate(replace(remittance, payments=(first, second)))
            assert result.content is None
            assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_darf_simples_n3_writes_bradesco_profile_and_every_contract_offset(remittance, darf_simples):
    cnpj = replace(
        darf_simples,
        taxpayer_tax_id="12345678000195",
        taxpayer_name="Comércio Ceará",
        period=date(2026, 11, 30),
        gross_revenue=Decimal("1234.56"),
        percentage=Decimal("12.34"),
        principal_amount=Decimal("99.01"),
        penalty_amount=Decimal("2.03"),
        interest_amount=Decimal("0.04"),
    )
    cpf = replace(
        darf_simples,
        period=date(2027, 1, 2),
        gross_revenue=Decimal("0.00"),
        percentage=Decimal("0.00"),
        principal_amount=Decimal("0.01"),
        penalty_amount=Decimal("0.00"),
        interest_amount=Decimal("0.00"),
        payer_reference="SIMPLES-02",
    )

    result = generate(replace(remittance, payments=(cnpj, cpf)))

    assert result.errors == ()
    header, batch, first, second, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == "" and all(len(record) == 240 for record in (header, batch, first, second, subtotal, trailer))
    assert header[:8] == "23700000" and header[163:174] == "08901600   "
    assert batch[:17] == "23700011C2218012 "
    assert batch[17:102] == header[17:102] and batch[222:] == "01" + " " * 16
    assert first[:17] == "2370001300001N000"
    assert first[17:37] == "SIMPLES-01".ljust(20) and first[37:57] == " " * 20
    assert first[57:87] == "COMERCIO CEARA".ljust(30)
    assert first[87:110] == "18122026" + "000000000010108"
    assert first[110:116] == "6106  "
    assert first[116:134] == "011234567800019518"
    assert first[134:142] == "30112026"
    assert first[142:157] == "000000000123456"
    assert first[157:164] == "0001234"
    assert first[164:209] == "000000000009901000000000000203000000000000004"
    assert first[209:240] == " " * 31
    assert second[:17] == "2370001300002N000"
    assert second[17:37] == "SIMPLES-02".ljust(20)
    assert second[95:110] == "000000000000001"
    assert second[110:134] == "6106  020005299822472518"
    assert second[134:142] == "02012027"
    assert second[142:164] == "0" * 22
    assert second[164:179] == "000000000000001"
    assert second[179:209] == "0" * 30 and second[209:240] == " " * 31
    assert subtotal[:41] == "23700015" + " " * 9 + "000004000000000000010109"
    assert trailer[:35] == "23799999" + " " * 9 + "000001000006000000"


def test_darf_simples_n3_accepts_15_7_15_digit_limits(remittance, darf_simples):
    payment = replace(
        darf_simples,
        gross_revenue=Decimal("9999999999999.99"),
        percentage=Decimal("99999.99"),
        principal_amount=Decimal("9999999999999.99"),
        penalty_amount=Decimal("0.00"),
        interest_amount=Decimal("0.00"),
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[95:110] == "9" * 15
    assert detail[142:157] == "9" * 15
    assert detail[157:164] == "9" * 7
    assert detail[164:179] == "9" * 15
    assert detail[179:209] == "0" * 30


@pytest.mark.parametrize("changes,field", [
    ({"taxpayer_tax_id": "123"}, "taxpayer_tax_id"),
    ({"taxpayer_tax_id": "52998224726"}, "taxpayer_tax_id"),
    ({"taxpayer_tax_id": "12345678000194"}, "taxpayer_tax_id"),
    ({"taxpayer_name": ""}, "taxpayer_name"), ({"taxpayer_name": "X" * 31}, "taxpayer_name"),
    ({"payer_reference": ""}, "payer_reference"), ({"payer_reference": "X" * 21}, "payer_reference"),
    ({"period": None}, "period"), ({"payment_date": None}, "payment_date"),
    ({"gross_revenue": Decimal("-0.01")}, "gross_revenue"),
    ({"gross_revenue": Decimal("1.001")}, "gross_revenue"),
    ({"gross_revenue": Decimal("10000000000000")}, "gross_revenue"),
    ({"percentage": Decimal("-0.01")}, "percentage"),
    ({"percentage": Decimal("1.001")}, "percentage"),
    ({"percentage": Decimal("100000")}, "percentage"),
    ({"principal_amount": Decimal("0")}, "principal_amount"),
    ({"principal_amount": Decimal("1.001")}, "principal_amount"),
    ({"penalty_amount": Decimal("-0.01")}, "penalty_amount"),
    ({"penalty_amount": Decimal("0.001")}, "penalty_amount"),
    ({"interest_amount": Decimal("-0.01")}, "interest_amount"),
    ({"interest_amount": Decimal("0.001")}, "interest_amount"),
    ({"our_number": "BANCO-001"}, "our_number"),
    ({"due_date": date(2026, 12, 20)}, "due_date"),
])
def test_invalid_darf_simples_n3_aborts_the_whole_batch(remittance, darf_simples, changes, field):
    invalid = replace(darf_simples, **{"payer_reference": "SIMPLES-INVALIDA", **changes})

    result = generate(replace(remittance, payments=(darf_simples, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_darf_simples_n3_rejects_total_that_does_not_fit_the_detail(remittance, darf_simples):
    invalid = replace(
        darf_simples,
        payer_reference="SIMPLES-TOTAL",
        principal_amount=Decimal("9999999999999.99"),
        penalty_amount=Decimal("0.01"),
    )

    result = generate(replace(remittance, payments=(darf_simples, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("total", invalid.payer_reference)]


@pytest.mark.parametrize("other_kind", ["account", "boleto", "pix", "concession", "fgts", "gps", "darf", "gare_sp"])
@pytest.mark.parametrize("simples_first", [False, True])
def test_darf_simples_n3_requires_an_exclusive_batch_in_both_orders(
    remittance, darf_simples, boleto, pix, concession, fgts, gps, darf, gare_sp, other_kind, simples_first,
):
    account, = remittance.payments
    other = {
        "account": account, "boleto": boleto, "pix": pix, "concession": concession,
        "fgts": fgts, "gps": gps, "darf": darf, "gare_sp": gare_sp,
    }[other_kind]
    payments = (darf_simples, other) if simples_first else (other, darf_simples)
    rejected = other if simples_first else darf_simples

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    reference = rejected.reference if isinstance(rejected, (AccountPayment, PixTransferPayment)) else rejected.payer_reference
    assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_darf_simples_n3_allows_99999_guides_but_rejects_100000(remittance, darf_simples):
    payments = (replace(darf_simples, taxpayer_tax_id=""),) + (darf_simples,) * 99998

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("taxpayer_tax_id", darf_simples.payer_reference)]
    result = generate(replace(remittance, payments=payments + (darf_simples,)))
    assert result.content is None and result.errors[0].field == "payments"


def test_federal_tax_batch_limit_uses_one_physical_detail_per_guide(remittance, gps):
    payments = (replace(gps, revenue_code=""),) + (gps,) * 99998
    result = generate(replace(remittance, payments=payments))
    assert result.content is None and result.errors[0].field == "revenue_code"
    result = generate(replace(remittance, payments=payments + (gps,)))
    assert result.content is None and result.errors[0].field == "payments"


def _fgts_barcode(cents=1201, agreement="0181", indicator="6", *, segment="5", dac_offset=0):
    prefix = f"8{segment}{indicator}"
    payload = f"{cents:011d}{agreement}" + "0" * 25
    digits = list(map(int, reversed(prefix + payload)))
    if indicator == "8":
        weights = (2, 3, 4, 5, 6, 7, 8, 9)
        remainder = sum(digit * weights[index % 8] for index, digit in enumerate(digits)) % 11
        dac = 11 - remainder if remainder > 1 else 0
    else:
        products = [digit * (2 if index % 2 == 0 else 1) for index, digit in enumerate(digits)]
        dac = (10 - sum(product // 10 + product % 10 for product in products)) % 10
    return f"{prefix}{(dac + dac_offset) % 10}{payload}"


@pytest.fixture
def fgts():
    return FGTSPayment(
        revenue_code="418", contributor_type="CNPJ", contributor_id="12345678000195",
        contributor_name="Empresa Contribuinte", barcode=_fgts_barcode(),
        fgts_identifier="FGTS-001", seal_number="LACRE-1", seal_digit="D1",
        payment_date=date(2026, 12, 18), payment_amount=Decimal("12.01"),
        payer_reference="FGTS-01", due_date=date(2026, 12, 20),
    )


def test_fgts_keeps_legacy_positional_constructor_and_bradesco_defaults():
    guide = FGTSPayment(
        "418", "CNPJ", "12345678000195", "Empresa Contribuinte", _fgts_barcode(),
        "FGTS-001", "LACRE-1", "D1", date(2026, 12, 18), Decimal("12.01"), "FGTS-01", "",
    )
    assert guide.due_date is None
    assert guide.concessionaire_name == "CAIXA ECONOMICA FEDERAL"


def test_fgts_writes_bradesco_o_w1_sequences_and_totals(remittance, fgts):
    cei = replace(
        fgts, revenue_code="345", contributor_type="CEI", contributor_id="123456789012",
        payer_reference="FGTS-02", payment_amount=Decimal("0.99"),
        barcode=_fgts_barcode(99, "0182"),
    )
    result = generate(replace(remittance, payments=(fgts, cei)))

    assert result.errors == ()
    header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer))
    assert (first_o[8:17], second_o[8:17]) == ("00001O000", "00003O000")
    assert (first_w1[8:16], second_w1[8:16]) == ("00002W19", "00004W19")
    assert first_o[:61] == "2370001300001O000" + fgts.barcode
    assert first_o[61:91] == "CAIXA ECONOMICA FEDERAL".ljust(30)
    assert first_o[91:122] == "2012202618122026000000000001201"
    assert second_o[:61] == "2370001300003O000" + cei.barcode
    assert batch[:17] == "23700011C2211012 " and batch[222:224] == "01"

    assert first_w1[:16] == "2370001300002W19"
    assert first_w1[16:176] == " " * 160
    assert first_w1[176:178] == "01"
    assert first_w1[178:184] == "0418  "
    assert first_w1[184:200] == "01" + fgts.contributor_id
    assert first_w1[200:216] == fgts.fgts_identifier.ljust(16)
    assert first_w1[216:225] == fgts.seal_number.ljust(9)
    assert first_w1[225:227] == fgts.seal_digit
    assert first_w1[227:] == " " * 13
    assert second_w1[:16] == "2370001300004W19"
    assert second_w1[178:184] == "0345  "
    assert second_w1[184:200] == "04" + "00123456789012"
    assert second_w1[200:227] == first_w1[200:227]
    assert second_w1[227:] == " " * 13
    assert subtotal[17:41] == "000006000000000000001300"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("indicator", ["6", "8"])
@pytest.mark.parametrize("short,complete,agreement", [
    ("418", "0418", "0181"), ("604", "0604", "0181"), ("327", "0327", "0182"),
    ("337", "0337", "0182"), ("345", "0345", "0182"),
])
def test_bradesco_fgts_normalizes_documented_revenue_codes(remittance, fgts, short, complete, agreement, indicator):
    barcode = _fgts_barcode(agreement=agreement, indicator=indicator)
    for revenue_code in (short, complete):
        guide = replace(fgts, revenue_code=revenue_code, barcode=barcode)
        result = generate(replace(remittance, payments=(guide,)))
        assert result.errors == ()
        _, _, segment_o, segment_w1, *_ = result.content.decode("ascii").splitlines()
        assert segment_o[17:61] == barcode
        assert segment_w1[178:184] == complete + "  "


@pytest.mark.parametrize("revenue_code,barcode", [
    pytest.param("418", _fgts_barcode(segment="4"), id="segmento-telecom"),
    pytest.param("418", _fgts_barcode(indicator="7"), id="indicador-7"),
    pytest.param("418", _fgts_barcode(dac_offset=1), id="dac-alterado"),
    pytest.param("418", _fgts_barcode(1202), id="valor-divergente"),
    pytest.param("418", _fgts_barcode(agreement="0182"), id="convenio-0182"),
    pytest.param("327", _fgts_barcode(agreement="0181"), id="convenio-0181"),
])
def test_bradesco_fgts_rejects_invalid_barcode_atomically(remittance, fgts, revenue_code, barcode):
    invalid = replace(fgts, revenue_code=revenue_code, barcode=barcode, payer_reference="FGTS-barcode-inv")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("barcode", invalid.payer_reference)]


@pytest.mark.parametrize("revenue_code", ["0417", "4180", "0000", "0605", "0181", "418A"])
def test_fgts_rejects_noncontracted_bradesco_revenue_codes(remittance, fgts, revenue_code):
    invalid = replace(fgts, revenue_code=revenue_code, payer_reference="FGTS-receita-inv")
    result = generate(replace(remittance, payments=(fgts, invalid)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"contributor_type": "CPF"}, "contributor_type"),
    ({"contributor_id": "1" * 13}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": "1" * 14}, "contributor_id"),
])
def test_fgts_rejects_invalid_contributor_type_or_document(remittance, fgts, changes, field):
    invalid = replace(fgts, payer_reference="FGTS-contrib-inv", **changes)
    result = generate(replace(remittance, payments=(fgts, invalid)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"payment_amount": Decimal("0"), "barcode": ""}, "payment_amount"),
    ({"barcode": "8" * 43}, "barcode"), ({"barcode": "1" + "0" * 43}, "barcode"),
    ({"due_date": None}, "due_date"), ({"concessionaire_name": ""}, "concessionaire_name"),
    ({"payment_amount": Decimal("0")}, "payment_amount"), ({"payer_reference": "x" * 21}, "payer_reference"),
    ({"our_number": "x" * 21}, "our_number"),
])
def test_fgts_reuses_o_validation_atomically(remittance, fgts, changes, field):
    invalid = replace(fgts, **{"payer_reference": "FGTS-o-invalido", **changes})
    result = generate(replace(remittance, payments=(fgts, invalid)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"fgts_identifier": ""}, "fgts_identifier"), ({"fgts_identifier": "x" * 17}, "fgts_identifier"),
    ({"seal_number": ""}, "seal_number"), ({"seal_number": "x" * 10}, "seal_number"),
    ({"seal_digit": ""}, "seal_digit"), ({"seal_digit": "x" * 3}, "seal_digit"),
])
def test_fgts_rejects_invalid_w1_identifiers_atomically(remittance, fgts, changes, field):
    invalid = replace(fgts, payer_reference="FGTS-w1-invalido", **changes)
    result = generate(replace(remittance, payments=(fgts, invalid)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_fgts_must_be_in_a_dedicated_bradesco_batch(remittance, fgts, concession, boleto, pix, gps):
    account, = remittance.payments
    for other in (account, concession, boleto, pix, gps):
        for payments in ((fgts, other), (other, fgts)):
            last = payments[-1]
            reference = last.reference if isinstance(last, (AccountPayment, PixTransferPayment)) else last.payer_reference
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_fgts_rejects_bradesco_maintenance(remittance, fgts):
    instruction = BradescoScheduleInstruction(fgts, "RET-FGTS-01", "cancel")
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("original_payment", fgts.payer_reference)]


def test_fgts_limit_counts_two_physical_details_per_guide(remittance, fgts):
    payments = (replace(fgts, barcode=""),) + (fgts,) * 49998
    result = generate(replace(remittance, payments=payments))
    assert result.content is None and result.errors[0].field == "barcode"
    result = generate(replace(remittance, payments=payments + (fgts,)))
    assert result.content is None and result.errors[0].field == "payments"


@pytest.fixture
def gare_sp():
    return GareSpPayment(
        tax_type="ICMS", revenue_code="0462", taxpayer_tax_id="12345678000195", taxpayer_name="Comércio Ceará",
        due_date=date(2026, 12, 15), state_registration="123456789012", label_number="54321", reference="112026",
        installment_number="3", revenue_amount=Decimal("1234.56"), penalty_amount=Decimal("7.89"),
        interest_amount=Decimal("0.42"), payment_date=date(2026, 12, 18), payer_reference="GARE-01", our_number="",
    )


@pytest.mark.parametrize("tax_type,form", [("ICMS", "22"), ("DR", "23"), ("ITCMD", "24")])
def test_gare_sp_writes_bradesco_n4_at_every_contract_offset(remittance, gare_sp, tax_type, form):
    result = generate(replace(remittance, payments=(replace(gare_sp, tax_type=tax_type),)))

    assert result.errors == ()
    header, batch, n4, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert all(len(record) == 240 for record in (header, batch, n4, subtotal, trailer))
    assert header[:8] == "23700000" and header[163:174] == "08901600   "
    assert batch[:17] == "23700011C22" + form + "012 "
    assert batch[17:102] == header[17:102] and batch[222:] == "01" + " " * 16
    assert n4[:17] == "2370001300001N000"
    assert n4[17:37] == "GARE-01".ljust(20)
    assert n4[37:57] == " " * 20
    assert n4[57:87] == "COMERCIO CEARA".ljust(30)
    assert n4[87:95] == "18122026"
    assert n4[95:110] == "000000000124287"
    assert n4[110:116] == "0462  "
    assert n4[116:118] == "01"
    assert n4[118:132] == "12345678000195"
    assert n4[132:134] == form
    assert n4[134:142] == "15122026"
    assert n4[142:154] == "123456789012"
    assert n4[154:167] == "0000000054321"
    assert n4[167:173] == "112026"
    assert n4[173:186] == "0000000000003"
    assert n4[186:201] == "000000000123456"
    assert n4[201:215] == "00000000000042"
    assert n4[215:229] == "00000000000789"
    assert n4[229:240] == " " * 11
    assert subtotal[17:41] == "000003000000000000124287"
    assert trailer[17:29] == "000001000005"


def test_gare_sp_sequences_totals_references_and_cpf(remittance, gare_sp):
    second = replace(
        gare_sp, taxpayer_tax_id="52998224725", payer_reference="GARE-02", reference="012027",
        revenue_amount=Decimal("0.950"), penalty_amount=Decimal("0"), interest_amount=Decimal("0"),
    )

    with localcontext() as context:
        context.prec = 3
        result = generate(replace(remittance, payments=(gare_sp, second)))

    assert result.errors == ()
    _, batch, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2222012 "
    assert (first[8:17], second[8:17]) == ("00001N000", "00002N000")
    assert second[17:37] == "GARE-02".ljust(20)
    assert second[95:110] == "000000000000095"
    assert second[116:132] == "0200052998224725"
    assert second[167:173] == "012027"
    assert second[201:229] == "0" * 28
    assert subtotal[17:41] == "000004000000000000124382"
    assert trailer[17:29] == "000001000006"


def test_gare_sp_keeps_interest_before_penalty_at_field_limits(remittance, gare_sp):
    payment = replace(
        gare_sp, revenue_amount=Decimal("0.02"), interest_amount=Decimal("999999999999.99"),
        penalty_amount=Decimal("999999999999.99"),
    )
    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    n4 = result.content.decode("ascii").splitlines()[2]
    assert n4[95:110] == "200000000000000"
    assert n4[186:201] == "000000000000002"
    assert n4[201:215] == "9" * 14
    assert n4[215:229] == "9" * 14


@pytest.mark.parametrize("changes,field", [
    ({"tax_type": "IPVA"}, "tax_type"), ({"tax_type": []}, "tax_type"),
    ({"revenue_code": "046"}, "revenue_code"), ({"revenue_code": "0000"}, "revenue_code"),
    ({"taxpayer_tax_id": "123"}, "taxpayer_tax_id"),
    ({"taxpayer_tax_id": "12345678901"}, "taxpayer_tax_id"),
    ({"taxpayer_tax_id": "12345678000194"}, "taxpayer_tax_id"),
    ({"taxpayer_name": ""}, "taxpayer_name"), ({"taxpayer_name": "X" * 31}, "taxpayer_name"),
    ({"payer_reference": ""}, "payer_reference"), ({"payer_reference": "X" * 21}, "payer_reference"),
    ({"due_date": "15122026"}, "due_date"), ({"payment_date": None}, "payment_date"),
    ({"state_registration": "123"}, "state_registration"), ({"state_registration": "1" * 13}, "state_registration"),
    ({"label_number": "5432X"}, "label_number"), ({"label_number": "1" * 14}, "label_number"),
    ({"reference": "12026"}, "reference"), ({"reference": "132026"}, "reference"),
    ({"reference": "110000"}, "reference"), ({"installment_number": "1X"}, "installment_number"),
    ({"installment_number": "1" * 14}, "installment_number"),
    ({"revenue_amount": Decimal("0")}, "revenue_amount"), ({"revenue_amount": Decimal("1.001")}, "revenue_amount"),
    ({"revenue_amount": Decimal("10000000000000")}, "revenue_amount"),
    ({"interest_amount": Decimal("-0.01")}, "interest_amount"), ({"interest_amount": Decimal("0.001")}, "interest_amount"),
    ({"interest_amount": Decimal("1000000000000")}, "interest_amount"),
    ({"penalty_amount": Decimal("-0.01")}, "penalty_amount"), ({"penalty_amount": Decimal("0.001")}, "penalty_amount"),
    ({"penalty_amount": Decimal("1000000000000")}, "penalty_amount"),
    ({"our_number": "BANCO"}, "our_number"), ({"receipt_messages": ("comprovante",)}, "receipt_messages"),
])
def test_gare_sp_invalid_fields_abort_the_whole_batch(remittance, gare_sp, changes, field):
    invalid = replace(gare_sp, **{"payer_reference": "GARE-INVALIDA", **changes})
    result = generate(replace(remittance, payments=(gare_sp, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_gare_sp_rejects_total_that_does_not_fit_n4(remittance, gare_sp):
    invalid = replace(
        gare_sp, payer_reference="GARE-TOTAL", revenue_amount=Decimal("9999999999999.99"),
        interest_amount=Decimal("0.01"),
    )
    result = generate(replace(remittance, payments=(gare_sp, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("total", "GARE-TOTAL")]


def test_gare_sp_schedule_requires_an_exclusive_form(remittance, gare_sp):
    original = BradescoScheduleInstruction(gare_sp, "RET-N4-01", "cancel")
    other = BradescoScheduleInstruction(replace(gare_sp, tax_type="DR", payer_reference="GARE-02"), "RET-N4-02", "cancel")
    result = generate(replace(remittance, payments=(original, other)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "GARE-02")]


@pytest.mark.parametrize("other_kind", ["account", "boleto", "pix", "concession", "fgts", "gps", "darf", "darf_simples"])
@pytest.mark.parametrize("gare_first", [True, False])
def test_gare_sp_requires_an_exclusive_batch_in_both_orders(
    remittance, gare_sp, boleto, pix, concession, fgts, gps, darf, darf_simples, other_kind, gare_first,
):
    account, = remittance.payments
    other = {
        "account": account, "boleto": boleto, "pix": pix, "concession": concession,
        "fgts": fgts, "gps": gps, "darf": darf, "darf_simples": darf_simples,
    }[other_kind]
    payments = (gare_sp, other) if gare_first else (other, gare_sp)
    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    error, = result.errors
    rejected = other if gare_first else gare_sp
    reference = rejected.reference if isinstance(rejected, (AccountPayment, PixTransferPayment)) else rejected.payer_reference
    assert (error.field, error.reference) == ("payments", reference)


@pytest.mark.parametrize("other_tax_type", ["DR", "ITCMD"])
@pytest.mark.parametrize("gare_first", [True, False])
def test_gare_sp_forms_cannot_share_a_batch_in_both_orders(remittance, gare_sp, other_tax_type, gare_first):
    other = replace(gare_sp, tax_type=other_tax_type, payer_reference="GARE-02")
    payments = (gare_sp, other) if gare_first else (other, gare_sp)
    rejected = other if gare_first else gare_sp
    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", rejected.payer_reference)]


def test_gare_sp_allows_99999_guides_but_rejects_100000(remittance, gare_sp):
    payments = (replace(gare_sp, revenue_code=""),) + (gare_sp,) * 99998
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", gare_sp.payer_reference)]

    result = generate(replace(remittance, payments=payments + (gare_sp,)))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_fgts_with_segment5_preserves_order_sequence_and_totals(remittance, fgts, segment5):
    wrapped = BradescoSegment5Payment(fgts, segment5)
    result = generate(replace(remittance, payments=(wrapped, fgts)))
    assert not result.errors, result.errors
    rows = result.content.decode('ascii').splitlines()
    details = [row for row in rows if row[7] == '3']
    assert [row[8:14] for row in details] == ['00001O', '00002W', '000035', '00004O', '00005W']
    assert details[2][17:26] == '000000123'
    assert rows[-2][17:41] == '000007000000000000002402'
    assert rows[-1][17:29] == '000001000009'


def test_fgts_with_segment5_preflights_physical_detail_count(remittance, fgts, segment5, monkeypatch):
    monkeypatch.setattr(bradesco, '_MAX_ACCOUNT_DETAIL_RECORDS', 4)
    wrapped = BradescoSegment5Payment(fgts, segment5)
    result = generate(replace(remittance, payments=(wrapped, fgts)))
    assert result.content is None
    assert result.errors[0].field == 'payments'


@pytest.mark.parametrize('kind', ['concession', 'gps'])
def test_bradesco_informative_w_precedes_segment5(remittance, concession, gps, segment5, kind):
    import pagfor

    payment = concession if kind == 'concession' else gps
    wrapped = BradescoSegment5Payment(payment, segment5)
    remit = replace(remittance, payments=(wrapped, payment))
    generator = pagfor.BradescoPagForGenerator()
    before = generator.generate(remit)
    info = pagfor.AcbrInformativeW(1, '1', 'Complemento')
    result = pagfor.AcbrInformativeWGenerator(generator).generate(remit, information=((info, info), None))
    assert not before.errors and not result.errors, result.errors
    old = before.content.decode('ascii').splitlines()
    rows = result.content.decode('ascii').splitlines()
    details = [row for row in rows if row[7] == '3']
    expected = 'O' if kind == 'concession' else 'N'
    assert [row[13] for row in details] == [expected, 'W', 'W', '5', expected]
    assert [row[8:13] for row in details] == [f'{n:05d}' for n in range(1, 6)]
    old_five = next(row for row in old if row[7] == '3' and row[13] == '5')
    assert details[3][:8] + details[3][13:] == old_five[:8] + old_five[13:]
    assert int(rows[-2][17:23]) == 7
    assert int(rows[-1][23:29]) == len(rows)


def test_fgts_rejects_generic_w_adapter_for_existing_w(remittance, fgts, segment5):
    import pagfor

    remit = replace(remittance, payments=(BradescoSegment5Payment(fgts, segment5),))
    result = pagfor.AcbrInformativeWGenerator(pagfor.BradescoPagForGenerator()).generate(
        remit, information=((pagfor.AcbrInformativeW(1, '1', 'Detalhe'),),))
    assert result.content is None and result.errors
