from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_bb_boleto_return, parse_bb_tax_return
from pagfor_bb_return_fixtures import contents, record, z


def lot(*rows, form="31", number=1, environment="  ", codes=""):
    return [record((1, f"001{number:04d}1C98{form}003"), (51, environment)), *rows,
            record((1, f"001{number:04d}5"), (18, f"{len(rows) + 2:06d}"), (231, codes))]


def boleto(seq=1, batch=1, code="00", movement="000", date_field="10122026", amount="000000000012345"):
    # Um banco iniciado por 52 também pode identificar o boleto principal na posição 18.
    return record((1, f"001{batch:04d}3{seq:05d}J{movement}"), (18, "52997000000000125451234567890123456789012345"),
                  (62, "Recebedora Exemplo"), (92, "11122026"),
                  (100, "000000000012545"), (115, "000000000000300"), (130, "000000000000100"),
                  (145, date_field), (153, amount), (183, "0000123EmpresaABCdef"), (203, "0000123BankABCdefGhi"),
                  (223, "09"), (231, code))


def j52(seq=2, batch=1, instruction="00", extra=None):
    return record((1, f"001{batch:04d}3{seq:05d}J {instruction}52"),
                  (20, "1000052998224725"), (36, "Pagador"), (76, "2012345678000195"), (92, "Beneficiário"),
                  (132, "2012345678000195" + "Avalista".ljust(40) if extra is None else extra))


def tax(seq=1, batch=1, form="16", movement="000", code="00", amount="000000000012345", date_field="10122026"):
    revenue = "006106" if form == "18" else "000056"
    # Campos numéricos e reservas seguem o tamanho de cada leiaute do BB.
    if form == "16":
        complement = form + "01122026" + "0" * 17 + amount + "0" * 30 + "11122026"
    elif form == "17":
        complement = form + "122026" + amount + "0" * 30
    elif form == "18":
        complement = form + "01122026" + "0" * 22 + amount + "0" * 30
    elif form in ("22", "23", "24"):
        complement = form + "11122026" + "0" * 25 + "122026" + "0" * 13 + amount + "0" * 28
    else:
        complement = form
    if form == "21":
        # Uma inscrição estadual de DARJ pode começar pelos mesmos dígitos que a forma DARF.
        complement = "16123456" + "0000000000001234" + amount + "0" * 45 + "11122026" + "122026"
    return record((1, f"001{batch:04d}3{seq:05d}N{movement}"), (18, "0000123EmpresaABCdef"),
                  (38, "0000123BankABCdefGhi"), (58, "Contribuinte"), (88, date_field), (96, amount),
                  (111, revenue + "01" + "11222333000181" + complement), (231, code))


@pytest.mark.parametrize("form,fields", [
    ("17", ((140, 155), (155, 170), (170, 185))),
    ("16", ((159, 174), (174, 189), (189, 204))),
    ("18", ((164, 179), (179, 194), (194, 209))),
    ("22", ((186, 201), (201, 215), (215, 229))),
    ("23", ((186, 201), (201, 215), (215, 229))),
    ("24", ((186, 201), (201, 215), (215, 229))),
    ("21", ((156, 171), (171, 186), (186, 201), (201, 216))),
])
@pytest.mark.parametrize("mode", ["consistent", "inconsistent", "optional", "maximum", "overflow"])
def test_bb_tax_return_reconciles_total_against_guide_components(form, fields, mode):
    """A baixa não deve confirmar um total incompatível com os componentes da guia."""
    row = bytearray(tax(form=form))
    if mode == "inconsistent":
        begin, end = fields[0]
        row[begin:end] = b"1".zfill(end - begin)
    elif mode == "optional":
        begin, end = fields[0]
        row[begin:end] = b"12300".zfill(end - begin)
        begin, end = fields[1]
        row[begin:end] = b"45".zfill(end - begin)
    elif mode in ("maximum", "overflow"):
        row[95:110] = b"9" * 15
        begin, end = fields[0]
        row[begin:end] = b"9" * (end - begin)
        if mode == "overflow":
            begin, end = fields[1]
            row[begin:end] = b"1".zfill(end - begin)

    result = parse_bb_tax_return(contents(lot(bytes(row), form=form), stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert payment.is_settled is (mode not in ("inconsistent", "overflow"))


def _references(row, payer_offset, bank_offset, payer, bank):
    row = bytearray(row)
    row[payer_offset:payer_offset + 20] = payer.encode("ascii").ljust(20)
    row[bank_offset:bank_offset + 20] = bank.encode("ascii").ljust(20)
    return bytes(row)


@pytest.mark.parametrize("reader,detail,form,payer_offset,bank_offset", [
    (parse_bb_boleto_return, boleto, "31", 182, 202),
    (parse_bb_tax_return, tax, "16", 17, 37),
])
@pytest.mark.parametrize("cross_batch", [False, True])
@pytest.mark.parametrize("second_payer,second_bank,expected", [
    ("PAYER-1", "BANK-2", False),
    ("PAYER-2", "BANK-1", False),
    ("PAYER-2", "BANK-2", True),
])
def test_bb_boleto_tax_collisions_are_not_settled(
    reader, detail, form, payer_offset, bank_offset, cross_batch, second_payer, second_bank, expected,
):
    """Catches duplicate company or bank references producing two automatic settlements."""
    first = _references(detail(), payer_offset, bank_offset, "PAYER-1", "BANK-1")
    second = _references(
        detail(seq=1 if cross_batch else 2, batch=2 if cross_batch else 1),
        payer_offset, bank_offset, second_payer, second_bank,
    )
    if reader is parse_bb_boleto_return:
        second = second[:21] + b"3" + second[22:60] + b"7" + second[61:]
    batches = (lot(first, form=form), lot(second, form=form, number=2)) if cross_batch else (lot(first, second, form=form),)
    result = reader(contents(*batches, stage="PROCESSAMEN"))

    payments = [payment for batch in result.batches for payment in batch.payments]
    assert [payment.is_settled for payment in payments] == [expected, expected]


@pytest.mark.parametrize("reader,detail,form,payer_offset,bank_offset", [
    (parse_bb_boleto_return, boleto, "31", 182, 202),
    (parse_bb_tax_return, tax, "16", 17, 37),
])
@pytest.mark.parametrize("reference", ["", "0" * 20, " 00 00 "])
def test_bb_boleto_tax_without_useful_identifiers_stays_for_conference(
    reader, detail, form, payer_offset, bank_offset, reference,
):
    """Catches settlement of a guide or boleto with no meaningful identifier."""
    row = _references(detail(), payer_offset, bank_offset, reference, reference)
    item = reader(contents(lot(row, form=form), stage="PROCESSAMEN")).batches[0].payments[0]
    assert not item.is_settled


@pytest.mark.parametrize("reader,detail,form,payer_offset,bank_offset", [
    (parse_bb_boleto_return, boleto, "31", 182, 202),
    (parse_bb_tax_return, tax, "16", 17, 37),
])
def test_bb_boleto_tax_zero_space_reference_does_not_collide(reader, detail, form, payer_offset, bank_offset):
    first = _references(detail(), payer_offset, bank_offset, " 00 00 ", "BANK-1")
    second = _references(detail(seq=2), payer_offset, bank_offset, " 00 00 ", "BANK-2")
    if reader is parse_bb_boleto_return:
        second = second[:21] + b"3" + second[22:60] + b"7" + second[61:]
    items = reader(contents(lot(first, second, form=form), stage="PROCESSAMEN")).batches[0].payments
    assert [item.is_settled for item in items] == [True, True]


@pytest.mark.parametrize("reader,detail,form,payer_offset,bank_offset", [
    (parse_bb_boleto_return, boleto, "31", 182, 202),
    (parse_bb_tax_return, tax, "16", 17, 37),
])
@pytest.mark.parametrize("invalid_field", ["payer", "bank"])
@pytest.mark.parametrize("control", ["\x00", "\t", "\x7f"])
def test_bb_boleto_tax_control_character_reference_stays_for_conference(
    reader, detail, form, payer_offset, bank_offset, invalid_field, control,
):
    """Catches a malformed reference confirming a payment despite a second valid reference."""
    invalid = "REF" + control + "123"
    payer, bank = (invalid, "BANK-1") if invalid_field == "payer" else ("PAYER-1", invalid)
    row = _references(detail(), payer_offset, bank_offset, payer, bank)
    item = reader(contents(lot(row, form=form), stage="PROCESSAMEN")).batches[0].payments[0]
    assert (item.payer_reference, item.our_number) == (payer, bank)
    assert not item.is_settled


def test_boleto_return_preserves_fields_and_optional_physical_complements():
    cancelled = _references(boleto(seq=4, movement="999", code="BF"), 182, 202, "CANCELLED", "CANCEL-BANK")
    cancelled = cancelled[:60] + b"7" + cancelled[61:]
    one = lot(boleto(), j52(), z(sequence=3), cancelled, j52(seq=5, instruction="99"))
    bb_line = _references(boleto(batch=2, code="03"), 182, 202, "SECOND-PAYER", "SECOND-BANK")
    two = lot(bb_line[:17] + b"00195" + bb_line[22:], form="30", number=2)
    result = parse_bb_boleto_return(contents(one, two))
    assert result.kind == "PROCESSAMEN" and [b.form for b in result.batches] == ["31", "30"]
    first, cancelled = result.batches[0].payments
    assert (first.payer_reference, first.our_number) == ("0000123EmpresaABCdef", "0000123BankABCdefGhi")
    assert first.barcode == "52997000000000125451234567890123456789012345" and first.beneficiary_name == "Recebedora Exemplo"
    assert first.payment_date == date(2026, 12, 10) and first.due_date == date(2026, 12, 11)
    assert (first.title_amount, first.discount, first.addition, first.payment_amount) == (
        Decimal("125.45"), Decimal("3"), Decimal("1"), Decimal("123.45"))
    assert first.is_settled and first.authentication.bank_protocol == "P" * 25
    complement = first.j52
    assert (complement.sequence, complement.instruction, complement.payer.name) == (2, "00", "Pagador")
    assert complement.beneficiary.registration_number == "012345678000195"
    assert complement.sacador_avalista.name == "Avalista"
    assert (cancelled.sequence, cancelled.movement, cancelled.occurrences) == (4, "999", ("BF",))
    assert not cancelled.is_settled and cancelled.authentication is None
    assert result.batches[1].payments[0].j52 is None and result.batches[1].payments[0].is_settled


def test_j52_preserves_opaque_complement_without_interpreting_it_as_a_guarantor():
    opaque = "chave@example.com".ljust(79) + "Id123".ljust(30)
    result = parse_bb_boleto_return(contents(lot(boleto(), j52(extra=opaque))))
    payment = result.batches[0].payments[0]
    assert payment.j52.raw_complement == opaque and payment.j52.sacador_avalista is None
    assert not payment.is_settled
    absent = parse_bb_boleto_return(contents(lot(boleto(), j52(extra="0" * 16))))
    assert absent.batches[0].payments[0].j52.sacador_avalista is None
    assert absent.batches[0].payments[0].is_settled


@pytest.mark.parametrize("form", ["16", "17", "18", "21", "22", "23", "24", "25", "26", "27"])
def test_tax_forms_use_header_and_preserve_the_120_character_complement(form):
    line = tax(form=form)
    result = parse_bb_tax_return(contents(lot(line, z(), form=form), stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert result.batches[0].form == form and payment.raw_complement == line[110:230].decode()
    assert (payment.payer_reference, payment.our_number) == ("0000123EmpresaABCdef", "0000123BankABCdefGhi")
    assert payment.taxpayer_name == "Contribuinte" and payment.payment_amount == Decimal("123.45")
    assert payment.payment_date == date(2026, 12, 10) and payment.authentication.legal_authentication == "A" * 64
    if form in ("25", "26", "27"):
        assert not payment.is_settled and payment.revenue_code is None
    else:
        assert payment.is_settled and payment.revenue_code == ("006106" if form == "18" else "000056")
        assert (payment.registration_type, payment.registration_number) == ("01", "11222333000181")


@pytest.mark.parametrize("reader,detail,form", [(parse_bb_boleto_return, boleto, "31"), (parse_bb_tax_return, tax, "16")])
@pytest.mark.parametrize("stage,environment,changes", [
    ("PREVIA", "  ", {}), ("RECUSADO", "  ", {}), ("PROCESSAMEN", "TS", {}),
    ("PROCESSAMEN", "  ", {"movement": "999"}), ("PROCESSAMEN", "  ", {"code": "00AA"}),
    ("PROCESSAMEN", "  ", {"amount": "0" * 15}), ("PROCESSAMEN", "  ", {"amount": " " * 15}),
    ("PROCESSAMEN", "  ", {"date_field": "31022026"}),
])
def test_both_readers_preserve_item_but_block_ineligible_settlement(reader, detail, form, stage, environment, changes):
    item = reader(contents(lot(detail(**changes), form=form, environment=environment), stage=stage)).batches[0].payments[0]
    assert not item.is_settled


def test_foreign_tax_identifier_currency_batch_and_auth_errors_do_not_settle():
    results = [
        parse_bb_boleto_return(contents(lot(boleto()[:222] + b"00" + boleto()[224:]))),
        parse_bb_boleto_return(contents(lot(boleto(), form="30"))),
        parse_bb_boleto_return(contents(lot(boleto(), j52()[:75] + b"0" + j52()[76:]))),
        parse_bb_tax_return(contents(lot(tax(form="17"), form="16"), stage="PROCESSAMEN")),
        parse_bb_tax_return(contents(lot(tax(), form="16", codes="AA"), stage="PROCESSAMEN")),
        parse_bb_boleto_return(contents(lot(boleto(), z(codes="ZZ")))),
    ]
    assert all(not result.batches[0].payments[0].is_settled for result in results)


def test_rejected_tax_keeps_movement_and_occurrences_without_a_settlement():
    result = parse_bb_tax_return(contents(lot(tax(movement="999", code="BF"), form="16"), stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert (payment.movement, payment.occurrences, payment.is_settled) == ("999", ("BF",), False)


@pytest.mark.parametrize("barcode", ["0" * 44, "00095" + "1" * 39, "52909" + "1" * 39])
def test_invalid_barcode_bank_or_currency_is_preserved_without_settlement(barcode):
    line = boleto()[:17] + barcode.encode() + boleto()[61:]
    payment = parse_bb_boleto_return(contents(lot(line))).batches[0].payments[0]
    assert payment.barcode == barcode and not payment.is_settled


@pytest.mark.parametrize("original,header,position,value", [
    ("16", "16", 111, " " * 22), ("16", "16", 111, "000000"), ("16", "16", 111, "000A56"),
    ("16", "16", 117, "05"), ("16", "16", 119, "0" * 14), ("16", "16", 119, "x" * 14),
    ("16", "16", 117, "02" + "1" * 14), ("18", "18", 111, "000056"),
    ("16", "21", 133, "16"), ("21", "16", 133, "16"), ("21", "21", 217, "31022026"),
    ("21", "21", 225, "132026"), ("16", "16", 135, " " * 78),
])
def test_invalid_tax_identity_or_incompatible_layout_keeps_raw_data(original, header, position, value):
    line = tax(form=original)
    line = line[:position - 1] + value.encode() + line[position - 1 + len(value):]
    payment = parse_bb_tax_return(contents(lot(line, form=header), stage="PROCESSAMEN")).batches[0].payments[0]
    assert payment.raw_complement == line[110:230].decode() and not payment.is_settled


@pytest.mark.parametrize("reader,data", [
    (parse_bb_boleto_return, contents(lot(j52(seq=1)))),
    (parse_bb_boleto_return, contents(lot(boleto(), j52(), j52(seq=3)))),
    (parse_bb_boleto_return, contents(lot(boleto(), z(), j52(seq=3)))),
    (parse_bb_boleto_return, contents(lot(boleto(), j52(instruction="99")))),
    (parse_bb_boleto_return, contents(lot(boleto(seq=2)))),
    (parse_bb_boleto_return, contents(lot(boleto(), j52()[:17] + b"53" + j52()[19:]))),
    (parse_bb_boleto_return, contents(lot())),
    (parse_bb_boleto_return, contents(lot(tax(), form="16"))),
    (parse_bb_tax_return, contents(lot(tax(), form="16"), stage="PROCESSAMEJ")),
    (parse_bb_tax_return, contents(lot(tax(), j52(), form="16"), stage="PROCESSAMEN")),
    (parse_bb_tax_return, contents(lot(tax(), form="11"), stage="PROCESSAMEN")),
    (parse_bb_tax_return, contents(lot(form="16"), stage="PROCESSAMEN")),
    (parse_bb_tax_return, contents(lot(tax(), z(), z(sequence=3), form="16"), stage="PROCESSAMEN")),
])
def test_bad_structure_has_no_partial_result(reader, data):
    with pytest.raises(ValueError):
        reader(data)
