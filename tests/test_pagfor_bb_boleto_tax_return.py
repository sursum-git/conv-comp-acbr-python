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
    return record((1, f"001{batch:04d}3{seq:05d}J{movement}"), (18, "5299" + "8" * 40),
                  (62, "Recebedora Exemplo"), (92, "11122026"),
                  (100, "000000000012545"), (115, "000000000000300"), (130, "000000000000100"),
                  (145, date_field), (153, amount), (183, "0000123EmpresaABCdef"), (203, "0000123BankABCdefGhi"),
                  (223, "09"), (231, code))


def j52(seq=2, batch=1, instruction="00", extra=None):
    return record((1, f"001{batch:04d}3{seq:05d}J {instruction}52"),
                  (20, "1000012345678901"), (36, "Pagador"), (76, "2012345678000195"), (92, "Beneficiário"),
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
                  (111, revenue + "01" + "12345678000190" + complement), (231, code))


def test_boleto_return_preserves_fields_and_optional_physical_complements():
    one = lot(boleto(), j52(), z(sequence=3), boleto(seq=4, movement="999", code="BF"), j52(seq=5, instruction="99"))
    bb_line = boleto(batch=2, code="03")
    two = lot(bb_line[:17] + b"001" + bb_line[20:], form="30", number=2)
    result = parse_bb_boleto_return(contents(one, two))
    assert result.kind == "PROCESSAMEN" and [b.form for b in result.batches] == ["31", "30"]
    first, cancelled = result.batches[0].payments
    assert (first.payer_reference, first.our_number) == ("0000123EmpresaABCdef", "0000123BankABCdefGhi")
    assert first.barcode == "5299" + "8" * 40 and first.beneficiary_name == "Recebedora Exemplo"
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
        assert (payment.registration_type, payment.registration_number) == ("01", "12345678000190")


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


@pytest.mark.parametrize("barcode", ["0" * 44, "0009" + "1" * 40, "5290" + "1" * 40])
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
