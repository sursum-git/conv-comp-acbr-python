from datetime import date
from decimal import Decimal

import pytest

import pagfor
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195" + "COV00001".ljust(20) + "01234900000000054769" + "EMPRESA"


def entry(segment, *fields, seq, lot=1):
    return record((1, f"756{lot:04d}3{seq:05d}{segment}"), *fields)


def a(*changes, seq=1, lot=1):
    return entry("A", (15, "00000075600001 0000000012345 "), (44, "FAVORECIDO".ljust(30, "A")),
                 (74, "DOC EMPRESA".ljust(20, "0")), (94, "09122026BRL" + "0" * 15 + f"{5032:015}"),
                 (135, "NOSSO NUMERO".ljust(20, "3")), (155, "10122026" + f"{5032:015}"),
                 (230, "000"), *changes, seq=seq, lot=lot)


def b(*changes, seq=2, lot=1):
    return entry("B", (18, "100012345678901"), (33, "RUA CENTRAL"), (128, "0" * 83),
                 (226, "0" * 7), *changes, seq=seq, lot=lot)


def pix_b(*changes, initiation="01", seq=2, lot=1):
    return b(
        (15, initiation), (18, "200012345678901"), (33, "TXID-SICOOB".ljust(35)), (68, "MENSAGEM PIX".ljust(60)),
        (128, "chave@exemplo.com".ljust(99)), *changes, seq=seq, lot=lot,
    )


def z(*changes, seq=3, lot=1):
    return entry("Z", (15, "A" * 64), (79, "P" * 25), (231, "00"), *changes, seq=seq, lot=lot)


def batch(*details, lot=1, service="20", form="01", header=(), trailer=()):
    return [record((1, f"756{lot:04d}1C{service}{form}045"), (18, ORIGIN), (223, "01"), *header), *details,
            record((1, f"756{lot:04d}5"), (18, f"{len(details)+2:06d}{5032:018}" + "0"*24), *trailer)]


def contents(*lots, header=(), trailer=()):
    rows = [record((1, "75600000"), (18, ORIGIN), (103, "SICOOB"), (143, "21012202615310200000108701600"), *header)]
    for lot in lots:
        rows.extend(lot)
    rows.append(record((1, "75699999"), (18, f"{len(lots):06}{len(rows)+1:06}000000"), *trailer))
    return b"\r\n".join(rows) + b"\r\n"


def payment(*details, production=True, **kwargs):
    file = contents(batch(*details, **kwargs))
    return pagfor.parse_sicoob_account_return(file, production=production).batches[0].payments[0]


def test_confirmed_account_payment_and_optional_z():
    item = payment(a(), b(), z())
    assert item.is_settled and payment(a(), b()).is_settled
    assert item.beneficiary_name == "FAVORECIDO".ljust(30, "A")
    assert item.payer_reference == "DOC EMPRESA".ljust(20, "0") and item.our_number == "NOSSO NUMERO".ljust(20, "3")
    assert item.effective_date == date(2026, 12, 10) and item.effective_amount == Decimal("50.32")
    assert item.beneficiary_document == "00012345678901"
    assert (item.authentication.code, item.authentication.protocol) == ("A"*64, "P"*25)
    assert item.pix is None
    assert not pagfor.parse_sicoob_account_return(contents(batch(a(), b()))).batches[0].payments[0].is_settled


def test_confirmed_payroll_return_uses_c30_and_exposes_the_service():
    """Catches payroll returns being rejected as if they were only supplier C/20 lots."""
    result = pagfor.parse_sicoob_account_return(
        contents(batch(a(), b(), service="30", header=((103, "FOLHA DEZEMBRO".ljust(40)),))), production=True,
    )

    lot, = result.batches
    assert lot.service == "30"
    assert lot.payroll_name == "FOLHA DEZEMBRO"
    assert lot.form == "01" and lot.payments[0].is_settled


@pytest.mark.parametrize("service,form", [("20", "01"), ("20", "45"), ("30", "01")])
def test_segment_a_is_preserved_for_account_pix_and_payroll(service, form):
    detail = a((218, "XY"), (227, "ABC"), (230, "3"))
    detail_b = pix_b() if form == "45" else b()
    header = ((103, "FOLHA".ljust(40)),) if service == "30" else ()
    file = contents(batch(detail, detail_b, service=service, form=form, header=header))
    for reader in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
        result = reader(file, production=True).batches[0].payments[0]
        assert result.raw_segment_a == detail.decode("latin-1")
        assert result.beneficiary_notice == "3"
        assert result.is_settled is False


def test_payroll_return_preserves_siape_information_for_manual_review():
    information = "12345123456789123456" + " " * 18 + "3 "
    file = contents(batch(a((178, information)), b(), service="30", header=((103, "FOLHA".ljust(40)),)))
    for reader in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
        payment, = reader(file, production=True).batches[0].payments
        assert payment.payroll_information == information
        assert payment.is_settled is False


def test_account_return_batch_keeps_its_existing_positional_constructor():
    original, = pagfor.parse_sicoob_account_return(contents(batch(a(), b()))).batches
    copied = type(original)(
        original.number, original.form, original.version, original.company_tax_id, original.agreement_code,
        original.debit_account, original.header_occurrences, original.trailer_occurrences, original.total_amount,
        original.payments,
    )

    assert copied.payments == original.payments
    assert copied.service == "20" and copied.payroll_name is None


@pytest.mark.parametrize("payroll_name", ["", " FOLHA", "0" * 40])
def test_payroll_return_with_invalid_name_stays_for_manual_review(payroll_name):
    result = pagfor.parse_sicoob_account_return(
        contents(batch(a(), b(), service="30", header=((103, payroll_name.ljust(40)),))), production=True,
    )

    lot, = result.batches
    assert lot.service == "30" and lot.payroll_name == payroll_name.rstrip(" ")
    assert not lot.payments[0].is_settled


@pytest.mark.parametrize("form", ["05", "41"])
def test_rejects_non_credit_payroll_forms(form):
    with pytest.raises(ValueError, match="C/20 ou C/30"):
        pagfor.parse_sicoob_account_return(
            contents(batch(a(), b(), service="30", form=form, header=((103, "FOLHA".ljust(40)),))),
        )


@pytest.mark.parametrize("form,changes,doc,expected", [
    ("05", (), "100012345678901", True),
    ("41", ((18, "018341"), (220, "00005")), "100012345678901", True),
    ("43", ((18, "018341"), (220, "00005")), ORIGIN[:15], True),
    ("43", ((18, "018341"), (220, "00005")), "100012345678901", False),
    ("41", ((18, "018341"), (220, "00100")), "100012345678901", False),
    ("41", ((18, "018341"), (220, "00005")), ORIGIN[:15], False),
    ("45", ((18, "009756"),), "100012345678901", False),
])
def test_forms_and_ownership(form, changes, doc, expected):
    result = payment(a(*changes), b((18, doc)), form=form)
    assert result.is_settled is expected


@pytest.mark.parametrize("initiation", ("01", "02", "03", "04"))
def test_pix_key_return_exposes_the_b_fields_for_manual_conference(initiation):
    raw_b = pix_b(initiation=initiation)
    item = payment(a((18, "009756")), raw_b, form="45")

    assert isinstance(item.pix, pagfor.SicoobAccountReturnPix)
    assert item.pix.sequence == 2
    assert item.pix.initiation == initiation
    assert item.pix.registration_type == "2"
    assert item.pix.registration_number == "00012345678901"
    assert item.pix.pix_txid == "TXID-SICOOB"
    assert item.pix.message == "MENSAGEM PIX"
    assert item.pix.pix_key == "chave@exemplo.com"
    assert item.pix.account_type is None
    assert item.raw_b_complement == raw_b[14:].decode("latin-1")
    assert not item.is_settled


def test_pix_b05_return_exposes_the_account_type_for_manual_conference():
    item = payment(
        a((18, "009756")),
        pix_b((33, "TXID-B05".ljust(35)), (68, " " * 60), (128, "02" + " " * 97), initiation="05"),
        form="45",
    )

    assert item.pix.initiation == "05"
    assert item.pix.pix_txid == "TXID-B05"
    assert item.pix.message == ""
    assert item.pix.pix_key is None
    assert item.pix.account_type == "02"
    assert not item.is_settled


def test_pix_return_keeps_unknown_initiation_raw_without_inventing_fields():
    item = payment(a((18, "009756")), pix_b(initiation="99"), form="45")

    assert item.pix is None
    assert item.raw_b_complement.startswith("99")
    assert not item.is_settled


@pytest.mark.parametrize("position,value", [
    (15, "999"), (18, "018"), (21, "000"), (42, "X"), (74, "0"*20), (135, " "*20),
    (155, "11122026"), (163, "0"*15), (178, "JUDICIAL"), (219, "X"), (231, "BD"), (231, "PD"),
    (231, "00AJ"), (231, "BS"), (231, "BF"),
])
def test_details_preserved_for_manual_review(position, value):
    assert not payment(a((position, value)), b()).is_settled


@pytest.mark.parametrize("complement", [
    b((15, " 01")), b((19, "0"*14)), b((151, "1")), b((227, "123456")), b((233, "X")),
])
def test_inconsistent_b(complement):
    assert not payment(a(), complement).is_settled


@pytest.mark.parametrize("complement", [z((15, "0"*64)), z((79, " "*25)), z((104, "X")), z((231, "PD"))])
def test_inconsistent_z(complement):
    assert not payment(a(), b(), complement).is_settled


@pytest.mark.parametrize("lot,header,trailer", [
    (batch(a(), b(), header=((223, "02"),)), (), ()), (batch(a(), b(), trailer=((24, "0"*18),)), (), ()),
    (batch(a(), b(), header=((33, "OUTRO"),)), (), ()), (batch(a(), b(), trailer=((231, "BD"),)), (), ()),
    (batch(a(), b()), ((103, "OUTRO"),), ()), (batch(a(), b()), ((152, "250000"),), ()),
    (batch(a(), b()), ((172, "TESTE"),), ()), (batch(a(), b()), (), ((36, "X"),)),
])
def test_envelope_and_totals_gate_settlement(lot, header, trailer):
    result = pagfor.parse_sicoob_account_return(contents(lot, header=header, trailer=trailer), production=True)
    assert not result.batches[0].payments[0].is_settled


@pytest.mark.parametrize("auth,protocol,number", [
    ("A"*64, "OUTRO", "OUTRO NUMERO"), ("OUTRO", "P"*25, "OUTRO NUMERO"), ("OUTRO", "OUTRO", "NOSSO NUMERO".ljust(20, "3")),
])
def test_global_identity(auth, protocol, number):
    first = batch(a(), b(), z())
    second = batch(a((135, number.ljust(20)),lot=2), b(lot=2),
                   z((15, auth.ljust(64)), (79, protocol.ljust(25)), lot=2), lot=2)
    result = pagfor.parse_sicoob_account_return(contents(first, second), production=True)
    assert not any(lot.payments[0].is_settled for lot in result.batches)


@pytest.mark.parametrize("field", ["payer_reference", "our_number", "code", "protocol"])
def test_left_aligned_identities_preserve_raw_and_prevent_ambiguous_settlement(field):
    def records(lot, identity):
        identifiers = {key: f"{key}{lot}" for key in ("payer_reference", "our_number", "code", "protocol")}
        identifiers[field] = identity
        return batch(a((74, identifiers["payer_reference"].ljust(20)), (135, identifiers["our_number"].ljust(20)), lot=lot),
                     b(lot=lot), z((15, identifiers["code"].ljust(64)), (79, identifiers["protocol"].ljust(25)), lot=lot),
                     lot=lot)

    raw = " 00007 AB"
    single = pagfor.parse_sicoob_account_return(contents(records(1, raw)), production=True).batches[0].payments[0]
    target = single.authentication if field in ("code", "protocol") else single
    assert getattr(target, field) == raw
    assert not single.is_settled

    if field != "payer_reference":
        result = pagfor.parse_sicoob_account_return(contents(records(1, "00007 AB"), records(2, raw)), production=True)
        assert not any(lot.payments[0].is_settled for lot in result.batches)
        controls = pagfor.parse_sicoob_account_return(contents(records(1, "00007 AB"), records(2, "7 AB")), production=True)
        assert all(lot.payments[0].is_settled for lot in controls.batches)


@pytest.mark.parametrize("data", [
    contents(), contents(batch()), contents(batch(a())), contents(batch(a(), z(seq=2))), contents(batch(b(seq=1))),
    contents(batch(a(), b(seq=3))), contents(batch(a(), b(), form="03")),
    contents(batch(a(), b(), header=((14, "040"),))), contents(batch(a(), b()), header=((164, "089"),)),
    contents(batch(a(), b()), header=((143, "1"),)), contents(batch(a(), b()), trailer=((24, "000001"),)),
    contents(batch(a(), b((231, "X"))))[:-3],
])
def test_rejects_unrecognized_or_incomplete_structure(data):
    with pytest.raises(ValueError):
        pagfor.parse_sicoob_account_return(data)
