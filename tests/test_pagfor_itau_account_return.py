from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_itau_account_return
from pagfor_bb_return_fixtures import record


def change(line, position, value):
    return line[:position - 1] + value.encode() + line[position - 1 + len(value):]


def file(*lots, version="080"):
    header = record((1, "34100000"), (15, version), (18, "212345678000195"),
                    (53, "01234 000000001234 7"), (143, "211122026"))
    rows = [header, *(item for lot in lots for item in lot)]
    rows.append(record((1, "34199999"), (18, f"{len(lots):06d}{len(rows) + 1:06d}")))
    return b"\r\n".join(rows) + b"\r\n"


def lot(*details, number=1, form="01", total=12345, codes=""):
    header = record((1, f"341{number:04d}1C20{form}040"), (18, "212345678000195"),
                    (53, "01234 000000001234 7"))
    return [header, *details, record((1, f"341{number:04d}5"), (18, f"{len(details)+2:06d}{total:018d}"),
                                     (231, codes))]


def a(seq=1, number=1, codes="00", movement="000"):
    return record((1, f"341{number:04d}3{seq:05d}A{movement}000341"),
                  (24, "01234 000000012345 0"), (44, "Favorecido com trinta posicoes"), (74, "000Abc"),
                  (94, "10122026REA"), (120, "000000000012345"), (135, "000BancoNumero1"),
                  (155, "10122026000000000012345"), (198, "00000712345678000195"), (231, codes))


def b(codes=""):
    return record((1, "3410001300001B"), (18, "212345678000195"), (33, "Rua A"), (128, "Caixa@empresa.com"), (231, codes))


def c(ref, cents):
    return record((1, "3410001300001C"), (15, "0" * 15), (38, "11122026"), (46, f"{cents:015d}" + "0" * 150),
                  (211, ref))


def z():
    return record((1, "3410001300001Z"), (15, "A" * 64), (79, "000Abc"), (104, "000BancoNumero1"))


def test_repeated_logical_sequence_invoices_authentication_and_totals():
    pending = change(a(seq=2, codes="BD"), 135, "OUTRO-NUMERO".ljust(15))
    first = lot(a(), b(), c("NF001", 12000), c("NF002", 345), z(), pending, total=24690)
    second_detail = change(change(a(number=2), 21, "033"), 135, "BANCO-NUMERO-2".ljust(15))
    second = lot(second_detail, form="41", number=2)
    result = parse_itau_account_return(file(first, second), production=True)
    assert result.file_version == "080" and result.batches[0].number == 1
    paid, scheduled = result.batches[0].payments
    assert paid.is_settled and not scheduled.is_settled and scheduled.occurrences == ("BD",)
    assert paid.beneficiary_name == "Favorecido com trinta posicoes" and paid.beneficiary_bank == "341"
    assert paid.destination_account == "01234 000000012345 0"
    assert (paid.payer_reference, paid.our_number, paid.bank_document) == ("000Abc", "000BancoNumero1", "000007")
    assert paid.payment_date == paid.effective_date == date(2026, 12, 10)
    assert paid.payment_amount == paid.effective_amount == Decimal("123.45")
    assert paid.beneficiary_information.email == "Caixa@empresa.com"
    assert paid.beneficiary_information.occurrences == ()
    assert [(i.reference, i.nominal_amount) for i in paid.invoices] == [("NF001", Decimal("120")), ("NF002", Decimal("3.45"))]
    assert paid.authentication.payer_reference == "000Abc" and paid.authentication.code == "A" * 64
    assert result.batches[1].payments[0].is_settled and result.batches[1].total_amount == Decimal("123.45")


@pytest.mark.parametrize("line", [
    a(codes="BD"), a(codes="CE"), a(codes="03"), a(codes="00RJ"), a(codes=""), a(movement="999"),
    change(a(), 155, "00000000"), change(a(), 163, "0" * 15), change(a(), 163, "000000000012346"),
    change(a(), 102, "USD"), change(a(), 135, " " * 15), change(a(), 24, "0" * 20),
    change(a(), 18, "009"), change(a(), 21, "033"),
    change(a(), 94, "12122026"), change(a(), 155, "12122026"),
])
def test_invalid_evidence_stays_available_without_automatic_settlement(line):
    item = parse_itau_account_return(file(lot(line)), production=True).batches[0].payments[0]
    assert not item.is_settled and item.payer_reference == "000Abc"


def test_unknown_origin_batch_errors_value_difference_or_divergent_complements_do_not_settle():
    assert not parse_itau_account_return(file(lot(a()))).batches[0].payments[0].is_settled
    for group in (lot(a(), total=0), lot(a(), codes="TA"), lot(a(), b("RJ")),
                  lot(a(), change(z(), 104, "OutroNumero")), lot(a(), change(z(), 15, " " * 64))):
        payment = parse_itau_account_return(file(group), production=True).batches[0].payments[0]
        assert not payment.is_settled


@pytest.mark.parametrize("details", [
    (a(), b(), c("NF001", 12344)), (a(), b(), change(c("NF001", 12345), 61, " " * 15)),
    (a(), change(b(), 19, "00000000000000"), c("NF001", 12345)), (change(a(), 113, "04"),),
    (change(a(movement="001"), 204, "0" * 14),),
])
def test_uncertain_identification_and_unreconciled_invoice_stay_manual(details):
    p = parse_itau_account_return(file(lot(*details)), production=True).batches[0].payments[0]
    assert not p.is_settled


@pytest.mark.parametrize("form,bank", [("01", "341"), ("05", "341"), ("06", "341"), ("03", "033"),
                                       ("07", "033"), ("41", "033"), ("43", "033")])
def test_public_account_forms_and_legacy_version(form, bank):
    line = change(change(a(), 21, bank), 102, "009")
    if bank != "341":
        line = change(line, 42, "X7")
    group = lot(line, form=form)
    assert parse_itau_account_return(file(group), production=True).batches[0].payments[0].is_settled
    assert not parse_itau_account_return(file(group, version="081"), production=True).batches[0].payments[0].is_settled


def test_verified_document_movements_require_internal_account():
    line = change(a(movement="001"), 204, "00001234567890")
    assert parse_itau_account_return(file(lot(line)), production=True).batches[0].payments[0].is_settled
    other = lot(change(line, 21, "033"), form="41")
    assert not parse_itau_account_return(file(other), production=True).batches[0].payments[0].is_settled


def test_ted_broker_ispb_return_remains_manual_and_preserves_b_tail():
    detail = change(change(change(a(), 18, "888"), 105, "01234567"), 113, "0000000")
    complement = change(b(), 233, "01234567")
    payment = parse_itau_account_return(file(lot(detail, complement, form="41")), production=True).batches[0].payments[0]

    assert not payment.is_settled
    assert payment.beneficiary_information.occurrences is None
    assert payment.beneficiary_information.raw_tail == "  01234567"


@pytest.mark.parametrize(("form", "occurrence"), [("10", "00"), ("10", "EM"), ("11", "EX")])
def test_order_payment_return_forms_are_available_only_for_manual_reconciliation(form, occurrence):
    line = change(a(codes=occurrence), 30, "0" * 12)

    payment = parse_itau_account_return(file(lot(line, form=form)), production=True).batches[0].payments[0]

    assert payment.destination_account == "01234 " + "0" * 12 + " 0"
    assert payment.occurrences == (occurrence,)
    assert not payment.is_settled


def test_order_payment_return_preserves_optional_b_c_z_without_automatic_settlement():
    line = change(a(), 30, "0" * 12)
    payment = parse_itau_account_return(
        file(lot(line, b(), c("NF-OP", 12345), z(), form="10")), production=True,
    ).batches[0].payments[0]

    assert payment.beneficiary_information.email == "Caixa@empresa.com"
    assert [(invoice.reference, invoice.nominal_amount) for invoice in payment.invoices] == [("NF-OP", Decimal("123.45"))]
    assert payment.authentication.our_number == "000BancoNumero1"
    assert not payment.is_settled


@pytest.mark.parametrize("details,refs,has_authentication", [
    ((c("NF001", 12345),), ["NF001"], False),
    ((c("NF001", 12000), c("NF002", 345), z()), ["NF001", "NF002"], True),
])
def test_direct_invoices_without_b_are_preserved_for_reconciliation(details, refs, has_authentication):
    payment = parse_itau_account_return(file(lot(a(), *details)), production=True).batches[0].payments[0]
    assert [invoice.reference for invoice in payment.invoices] == refs
    assert (payment.authentication is not None) == has_authentication
    assert payment.beneficiary_information is None and not payment.is_settled


@pytest.mark.parametrize("segment,position", [("C", 30), ("C", 37), ("C", 231), ("C", 240),
                                             ("Z", 99), ("Z", 103), ("Z", 119), ("Z", 240)])
def test_reserved_positions_c_and_z_block_settlement_without_creating_occurrences(segment, position):
    invoice = c("NF001", 12345)
    auth = z()
    if segment == "C":
        invoice = change(invoice, position, "!")
    else:
        auth = change(auth, position, "!")
    payment = parse_itau_account_return(file(lot(a(), b(), invoice, auth)), production=True).batches[0].payments[0]
    assert payment.invoices[0].reference == "NF001" and payment.authentication.code == "A" * 64
    assert payment.occurrences == ("00",) and not payment.is_settled


@pytest.mark.parametrize("content", [
    file(), file(lot()), file(lot(b())), file(lot(a(), b(), b())), file(lot(a(), c("N", 1), b())),
    file(lot(a(), b(), z(), c("N", 1))), file(lot(a(), change(z(), 9, "00002"))), file(lot(a(seq=2))),
    file(lot(a(), form="45")), file(lot(a(), form="31")), change(file(lot(a())), 143, "1"),
    file(lot(a()), version="999"), file(lot(a()))[:-8], file(lot(a())[:-1]),
])
def test_invalid_file_has_no_partial_results(content):
    with pytest.raises(ValueError):
        parse_itau_account_return(content, production=True)


def test_production_requires_a_real_boolean():
    with pytest.raises(TypeError):
        parse_itau_account_return(file(lot(a())), production="true")
