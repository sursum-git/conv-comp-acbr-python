from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_bradesco_account_return
from pagfor_bb_return_fixtures import record


def change(row, pos, value):
    return row[:pos - 1] + value.encode("latin-1") + row[pos - 1 + len(value):]


ORIGIN = "212345678000195" + "Conv-A".ljust(20) + "00123X0000000043212 " + "Empresa"


def a(seq=1, ours="000Banco000abc"):
    return record((1, f"23700013{seq:05}A00000023700123X0000000012342 "), (44, "Nome com trinta caracteres".ljust(30, "A")),
                  (74, "000EmpresaDoc"), (94, "10122026BRL" + "0" * 15 + f"{12345:015}"),
                  (135, ours), (155, "10122026" + f"{12345:015}"), (230, "000"))


def b(seq=2, doc="100012345678901"):
    return record((1, f"23700013{seq:05}B"), (18, doc))


def complement(kind, seq, *fields):
    return record((1, f"23700013{seq:05}{kind}"), *fields)


def z(seq=2):
    return complement("Z", seq, (15, "A" * 64), (79, "0Protocolo"), (231, "00"))


def batch(*rows, form="01", total=12345, number=1):
    return [record((1, f"237{number:04}1C20{form}045"), (18, ORIGIN), (223, "01")),
            *(change(row, 4, f"{number:04}") for row in rows),
            record((1, f"237{number:04}5"), (18, f"{len(rows)+2:06}{total:018}" + "0" * 18 + "000001"))]


def content(*batches, marker="   "):
    rows = [record((1, "23700000"), (18, ORIGIN), (143, "211122026120000000045089"), (172, marker))]
    rows.extend(row for group in batches for row in group)
    rows.append(record((1, "23799999"), (18, f"{len(batches):06}{len(rows)+1:06}000000")))
    return b"\r\n".join(rows) + b"\r\n"


def read(*rows, **kwargs):
    return parse_bradesco_account_return(content(batch(*rows, **kwargs)), production=True).batches[0].payments[0]


def test_payment_confirmation_without_b_and_multipag_authentication_fields():
    payment = read(a(), z())
    assert payment.is_settled and payment.beneficiary_document is None
    assert len(payment.beneficiary_name) == 30 and payment.effective_date == date(2026, 12, 10)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert (payment.payer_reference, payment.our_number) == ("000EmpresaDoc", "000Banco000abc")
    assert (payment.authentication.code, payment.authentication.protocol, payment.authentication.conversion_indicator
            ) == ("A" * 64, "0Protocolo", "   ")


@pytest.mark.parametrize("field,value", [(15, "300"), (231, "BD"), (231, "00BF"), (155, "12122026"), (163, "0" * 15),
                                         (135, "0" * 20), (102, "USD"), (42, " "), (21, "001"), (227, "!")])
def test_ambiguous_credit_is_manual(field, value):
    assert not read(change(a(), field, value)).is_settled


def test_physical_sequence_and_identification_in_b():
    payment = read(a(), b(), z(3))
    assert payment.is_settled and payment.beneficiary_document == "00012345678901"
    assert payment.raw_b_complement == b()[14:].decode() and payment.authentication.sequence == 3
    assert not read(a(), b(doc="9" + "1" * 14)).is_settled


@pytest.mark.parametrize("form,doc,expected", [
    ("03", "100012345678901", True), ("41", "100012345678901", True), ("43", "212345678000195", True),
    ("41", "212345678000195", False), ("43", "100012345678901", False),
])
def test_ted_requires_routing_and_titularity(form, doc, expected):
    ted = change(change(a(), 18, "018001"), 220, "00010CC")
    assert read(ted, b(doc=doc), form=form).is_settled == expected
    assert not read(change(ted, 18, "988"), b(doc=doc), form=form).is_settled


@pytest.mark.parametrize("purpose,settled", [
    ("00100", False), ("00000", False), ("99999", False), ("00110", False),
    ("00012", True), ("00010", True), ("00027", True),
])
def test_ted_purpose_is_preserved_and_judicial_or_zero_purpose_needs_reconciliation(purpose, settled):
    ted = change(change(a(), 18, "018001"), 220, purpose + "CC")
    item = read(ted, b(), form="41")
    assert item.is_settled == settled
    assert item.ted_purpose == purpose and item.effective_amount == Decimal("123.45")


def test_same_owner_purpose_matches_beneficiary_document():
    ted = change(change(a(), 18, "018001"), 220, "00110CC")
    assert read(ted, b(doc="212345678000195"), form="43").is_settled


def test_complements_with_tax_and_debit_list_are_preserved():
    taxes = complement("C", 3, (18, f"{235:015}" + "0" * 60), (93, "01234X0000000099991 "), (113, "0" * 15),
                       (128, "01234567890123456789"))
    debit = complement(
        "5", 4, (18, "123456789"), (33, "00123"), (38, "00456"), (43, "Observacao".ljust(50)),
        (93, "001" + "0" * 14 + "1"), (231, "BD"),
    )
    payment = read(a(), b(), taxes, debit, z(5))
    assert payment.additional_data.income_tax == Decimal("2.35") and payment.additional_data.payment_account.startswith("01")
    assert payment.debit_list.number == "123456789" and payment.debit_list.occurrences == ("BD",)
    assert (payment.debit_list.entry_code, payment.debit_list.statement_second_line, payment.debit_list.company_usage) == (
        "00123", "00456", "Observacao".ljust(50),
    )
    assert not payment.is_settled


def test_debit_list_preserves_judicial_tail_for_ted_deposit():
    ted = change(change(a(), 18, "018001"), 220, "00100CC")
    debit = complement(
        "5", 3, (136, "Reclamante".ljust(30)), (166, "PROC-2026".ljust(25)), (191, "123456789012345"),
    )

    payment = read(ted, b(), debit, z(4), form="03")

    assert payment.debit_list is not None
    assert (
        payment.debit_list.judicial_claimant_name,
        payment.debit_list.judicial_process_number,
        payment.debit_list.judicial_pis_pasep,
    ) == ("Reclamante".ljust(30), "PROC-2026".ljust(25), "123456789012345")
    assert not payment.is_settled


def test_savings_confirmation_with_and_without_optional_c():
    assert read(a(), form="05").is_settled
    adjustment = complement("C", 2, (18, "0" * 75), (113, "0" * 35))
    item = read(a(), adjustment, z(3), form="05")
    assert item.additional_data.income_tax == Decimal("0.00") and not item.is_settled
    assert item.authentication.sequence == 3


def test_repeated_c_preserves_order_and_prevents_automatic_settlement():
    first = complement("C", 3, (18, f"{235:015}" + "0" * 60), (113, "0" * 35))
    second = complement("C", 4, (18, f"{481:015}" + "0" * 60), (113, "0" * 35))
    item = read(a(), b(), first, second, z(5))
    assert tuple(c.income_tax for c in item.additional_data_items) == (Decimal("2.35"), Decimal("4.81"))
    assert item.additional_data == item.additional_data_items[0]
    assert item.raw_c_complements == (first.decode("ascii"), second.decode("ascii"))
    assert not item.is_settled


@pytest.mark.parametrize("offset,value", [(15, " " * 64), (79, "0" * 25), (107, "X"), (231, "RJ")])
def test_authentication_requires_both_references_and_clean_reserved_data(offset, value):
    item = read(a(), change(z(), offset, value))
    assert item.authentication is not None and not item.is_settled


@pytest.mark.parametrize("offset,value", [(18, "700001"), (178, "JUD"), (220, "     "), (225, "XX")])
def test_special_or_incomplete_ted_is_preserved(offset, value):
    ted = change(change(a(), 18, "018001"), 220, "00010CC")
    assert not read(change(ted, offset, value), b(), form="03").is_settled


def test_pix_and_converted_credit_preserve_evidence_without_automatic_settlement():
    key = change(b(), 15, "02 ")
    key = change(key, 128, "Nome@exemplo.org")
    out = parse_bradesco_account_return(content(batch(change(a(), 18, "009001"), key, z(3), form="45"),
                                                marker="PIX"), production=True)
    item = out.batches[0].payments[0]
    assert not item.is_settled and item.raw_b_complement == key[14:].decode()
    item = read(a(), change(z(), 104, "PIX"))
    assert not item.is_settled and item.authentication.conversion_indicator == "PIX"


@pytest.mark.parametrize("occurrence", ["00", "5I", "5J"])
def test_order_payment_return_is_available_for_reconciliation_without_automatic_settlement(occurrence):
    order = change(change(a(), 178, "RETIRE COM DOCUMENTO"), 231, occurrence)
    debit = complement("5", 3, (18, "123456789"), (231, occurrence))
    result = parse_bradesco_account_return(content(batch(order, b(), debit, z(4), form="10")), production=True)

    batch_result, = result.batches
    payment, = batch_result.payments
    assert batch_result.form == "10"
    assert payment.information == "RETIRE COM DOCUMENTO".ljust(40)
    assert payment.debit_list is not None and payment.debit_list.occurrences == (occurrence,)
    assert payment.authentication is not None and payment.authentication.sequence == 4
    assert occurrence in payment.occurrences
    assert not payment.is_settled


def test_production_identity_duplicate_numbers_and_control_totals():
    assert not parse_bradesco_account_return(content(batch(a()))).batches[0].payments[0].is_settled
    assert not read(a(), total=12346).is_settled
    first, second = batch(a()), batch(a(), number=2)
    out = parse_bradesco_account_return(content(first, second), production=True)
    assert [r.is_settled for lot in out.batches for r in lot.payments] == [False, False]
    first[0] = change(first[0], 33, "Outro")
    assert not parse_bradesco_account_return(content(first), production=True).batches[0].payments[0].is_settled


def test_currency_total_and_mixed_pix_marker_block_otherwise_valid_credit():
    first = batch(a())
    first[-1] = change(first[-1], 42, "0" * 17 + "1")
    assert not parse_bradesco_account_return(content(first), production=True).batches[0].payments[0].is_settled
    second = batch(a(ours="Pix"), form="45", number=2)
    out = parse_bradesco_account_return(content(batch(a()), second), production=True)
    assert [group.payments[0].is_settled for group in out.batches] == [False, False]


@pytest.mark.parametrize("rows", [(z(),), (a(), z(), b(3)), (a(), b(3)),
                                  (a(), complement("Q", 2)), ()])
def test_rejects_invalid_order_sequence_and_empty_batch(rows):
    with pytest.raises(ValueError):
        read(*rows)


@pytest.mark.parametrize("data", [change(content(batch(a())), 143, "1"), change(content(batch(a())), 164, "088"),
                                 content([change(batch(a())[0], 14, "044"), *batch(a())[1:]])])
def test_rejects_other_file_or_batch_layout(data):
    with pytest.raises(ValueError):
        parse_bradesco_account_return(data)
