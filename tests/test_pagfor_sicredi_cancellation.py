from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import DarfPayment, DarfSimplesPayment, GpsPayment, PaymentRemittance, SicrediPagForGenerator
from pagfor_bb_return_fixtures import record
from test_pagfor_sicredi_account_return import ORIGIN
from test_pagfor_sicredi import boleto, concession, order_payment, remittance
from test_pagfor_sicredi_current_taxes import COMPANY


def changed(line, start, value):
    return line[:start] + value + line[start + len(value):]


def content(lines):
    return ("\r\n".join(lines) + "\r\n").encode("latin-1")


_CONCESSION_BARCODE = "82680000000180700010000000000000000000000001"


def concession_o(reference, cents=1807, sequence=1, **changes):
    fields = {
        "barcode": _CONCESSION_BARCODE,
        "name": "Aguas do Sul",
        "due_date": "18122026",
        "payment_date": "15122026",
        "amount": f"{cents:015d}",
        "bank_reference": " " * 20,
        "reserved": " " * 68,
        "occurrences": " " * 10,
    } | changes
    return record(
        (1, f"74800013{sequence:05d}O000"),
        (18, fields["barcode"]),
        (62, fields["name"].upper().ljust(30)),
        (92, fields["due_date"]),
        (100, fields["payment_date"]),
        (108, fields["amount"]),
        (123, reference.ljust(20)),
        (143, fields["bank_reference"]),
        (163, fields["reserved"]),
        (231, fields["occurrences"]),
    ).decode("latin-1")


def current_concession(*details, file_version="089", batch_version="012", total=None):
    if total is None:
        total = sum(int(detail[107:122]) for detail in details if detail[13] == "O")
    header = record(
        (1, "74800000"), (18, ORIGIN), (103, "SICREDI".ljust(40) + "1"),
        (144, f"11122026090503000078{file_version}01600"),
    ).decode("latin-1")
    head = record((1, f"74800011C2211{batch_version}"), (18, ORIGIN), (223, "01")).decode("latin-1")
    tail = record((1, "74800015"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18)).decode("latin-1")
    trailer = record((1, "74899999"), (18, f"000001{len(details) + 4:06d}000000")).decode("latin-1")
    return [header, head, *details, tail, trailer]


def cancel_concession(lines, **changes):
    options = dict(payer_references=("GUIA-03", "GUIA-01"), last_file_sequence=80,
                   generated_at=datetime(2026, 12, 11, 16, 30, 2))
    return SicrediPagForGenerator().generate_cancellation(content(lines), **(options | changes))


def test_reissues_selected_current_concessions_in_physical_order():
    original = current_concession(
        concession_o("GUIA-01", 1225), concession_o("GUIA-02", 1224, 2), concession_o("GUIA-03", 1223, 3),
    )

    result = cancel_concession(original)

    assert result.errors == ()
    out = result.content.decode("latin-1").splitlines()
    assert len(out) == 6 and all(len(line) == 240 for line in out)
    assert out[0] == changed(original[0], 143, "11122026163002000081")
    assert out[1] == original[1]
    assert out[2] == changed(original[2], 14, "999")
    assert out[3] == changed(changed(original[4], 8, "00002"), 14, "999")
    assert out[-2] == changed(original[-2], 17, "000004" + f"{2448:018d}")
    assert out[-1] == changed(original[-1], 23, "000006")


def test_cancellation_accepts_one_current_concession_as_a_five_record_file():
    original = current_concession(concession_o("GUIA-01"))

    result = cancel_concession(original, payer_references=("GUIA-01",))

    assert result.errors == ()
    out = result.content.decode("latin-1").splitlines()
    assert len(out) == 5
    assert out[2][14:17] == "999"
    assert out[-2][17:41] == "000003000000000000001807"
    assert out[-1][23:29] == "000005"


def test_cancellation_accepts_generated_current_concession(remittance, concession):
    original = SicrediPagForGenerator().generate(
        replace(remittance, payments=(concession,)), concession_layout="current_089_012",
    )

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(concession.payer_reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == () and result.errors == ()
    output = result.content.decode("ascii").splitlines()
    assert output[0][143:163] == "10122026090504000079"
    assert output[1] == original.content.decode("ascii").splitlines()[1]
    assert output[2][14:17] == "999"
    assert output[-2][17:41] == "000003000000000000001807"
    assert output[-1][23:29] == "000005"


def test_cancellation_reissues_selected_current_order_payment(remittance, order_payment):
    """Catches the cancellation reader rejecting the current C/20/10/045 OP envelope."""
    second = replace(order_payment, reference="OP-SECOND", amount=Decimal("10.00"))
    original = SicrediPagForGenerator().generate(
        replace(remittance, payments=(order_payment, second)), account_layout="current_089_045",
    )

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(second.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert result.errors == ()
    before = original.content.decode("ascii").splitlines()
    output = result.content.decode("ascii").splitlines()
    assert len(output) == 6 and all(len(line) == 240 for line in output)
    assert output[0] == changed(before[0], 143, "10122026090504000079")
    assert output[1] == before[1]
    assert output[2] == changed(changed(before[4], 8, "00001"), 14, "999")
    assert output[3] == changed(before[5], 8, "00002")
    assert output[-2] == changed(before[-2], 17, "000004000000000000001000")
    assert output[-1] == changed(before[-1], 23, "000006")


def test_cancellation_rejects_current_order_payment_above_limit(remittance, order_payment):
    """Catches reissuing an OP source above the R$ 10 mil limit that inclusion enforces."""
    original = SicrediPagForGenerator().generate(
        replace(remittance, payments=(order_payment,)), account_layout="current_089_045",
    )
    rows = original.content.decode("ascii").splitlines()
    cents = 1_000_001
    rows[2] = changed(rows[2], 119, f"{cents:015d}")
    rows[-2] = changed(rows[-2], 23, f"{cents:018d}")

    result = SicrediPagForGenerator().generate_cancellation(
        content(rows), payer_references=(order_payment.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert result.content is None
    assert result.errors[0].field == "original_content"


@pytest.mark.parametrize("mutate", [
    lambda rows: [changed(rows[0], 163, "082"), *rows[1:]],
    lambda rows: [rows[0], changed(rows[1], 13, "042"), *rows[2:]],
    lambda rows: [*rows[:2], changed(rows[2], 14, "999"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 230, "BD"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 17, "1" * 44), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 142, "BANCO"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 162, "RESERVADO"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 91, "32122026"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 107, "0" * 15), *rows[3:]],
    lambda rows: [*rows[:-2], changed(rows[-2], 23, "000000000000000001806"), rows[-1]],
])
def test_cancellation_rejects_invalid_current_concession(mutate):
    result = cancel_concession(mutate(current_concession(concession_o("GUIA-01"))), payer_references=("GUIA-01",))

    assert result.content is None and result.errors


def test_cancellation_rejects_concession_complements_and_missing_or_duplicate_selected_reference():
    detail = concession_o("GUIA-01")
    supplement = changed(record((1, "7480001300002W"), (15, " " * 226)).decode("latin-1"), 8, "00002")
    with_w = current_concession(detail, supplement)
    assert cancel_concession(with_w, payer_references=("GUIA-01",)).content is None

    duplicated = current_concession(concession_o("GUIA-01"), concession_o("GUIA-01", 1808, 2))
    assert cancel_concession(duplicated, payer_references=("GUIA-01",)).content is None
    assert cancel_concession(current_concession(concession_o("GUIA-01")), payer_references=("AUSENTE",)).content is None


def test_cancellation_allows_an_unselected_optional_concession_reference():
    original = current_concession(concession_o("GUIA-01"), concession_o("", 1808, 2))

    result = cancel_concession(original, payer_references=("GUIA-01",))

    assert result.errors == ()
    assert result.content.decode("latin-1").splitlines()[2][14:17] == "999"


def test_cancellation_preserves_the_accepted_blank_lot_marker_for_current_concession():
    original = current_concession(concession_o("GUIA-01"))
    original[1] = changed(original[1], 222, "  ")

    result = cancel_concession(original, payer_references=("GUIA-01",))

    assert result.errors == ()
    assert result.content.decode("latin-1").splitlines()[1] == original[1]


def test_cancellation_limits_current_concessions_to_ten_thousand_details():
    details = [concession_o(f"REF-{index:05d}", sequence=index + 1) for index in range(10000)]
    allowed = current_concession(*details)

    assert cancel_concession(allowed, payer_references=("REF-09999",)).errors == ()

    too_many = current_concession(*details, concession_o("REF-10000", sequence=10001))
    assert cancel_concession(too_many, payer_references=("REF-10000",)).content is None


def current_tax_payment(form, reference):
    if form == "17":
        return GpsPayment(
            "2100", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("12.34"), Decimal("0"),
            Decimal("0"), date(2026, 12, 15), reference, "",
        )
    if form == "16":
        return DarfPayment(
            "0561", "12345678000195", "Empresa", date(2026, 11, 30), "23", Decimal("10"),
            Decimal("2.10"), Decimal("0.33"), date(2026, 12, 18), date(2026, 12, 15), reference, "",
        )
    return DarfSimplesPayment(
        "12345678000195", "Empresa", date(2026, 11, 30), Decimal("845.76"), Decimal("2.58"),
        Decimal("10"), Decimal("2.10"), Decimal("0.33"), date(2026, 12, 15), reference, "",
    )


def current_taxes(*payments):
    return SicrediPagForGenerator().generate(
        PaymentRemittance(COMPANY, 78, datetime(2026, 12, 10, 9, 5, 3), payments),
        concession_layout="current_089_012",
    )


@pytest.mark.parametrize(("form", "reference"), [("17", "gps-1"), ("16", "darf-1"), ("18", "simples-1")])
def test_cancellation_reissues_generated_current_tax_as_n999(form, reference):
    """Catches N1/N2/N3 cancellation falling back to the legacy profile or changing fiscal data."""
    original = current_taxes(current_tax_payment(form, reference))

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == () and result.errors == ()
    before = original.content.decode("ascii").splitlines()
    output = result.content.decode("ascii").splitlines()
    assert len(output) == 5 and all(len(row) == 240 for row in output)
    assert output[0] == changed(before[0], 143, "10122026090504000079")
    assert output[1] == before[1]
    assert output[2] == changed(before[2], 14, "999")
    assert output[-2:] == before[-2:]


def test_cancellation_reissues_selected_current_taxes_in_physical_order():
    """Catches a request order changing N order, sequences, or the tax batch total."""
    original = current_taxes(
        current_tax_payment("17", "gps-1"), current_tax_payment("17", "gps-2"), current_tax_payment("17", "gps-3"),
    )

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=("gps-3", "gps-1"), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == () and result.errors == ()
    before = original.content.decode("ascii").splitlines()
    output = result.content.decode("ascii").splitlines()
    assert output[2] == changed(before[2], 14, "999")
    assert output[3] == changed(changed(before[4], 8, "00002"), 14, "999")
    assert output[-2][17:41] == "000004" + f"{2 * int(before[2][95:110]):018d}"
    assert output[-1][23:29] == "000006"


def test_cancellation_allows_unselected_blank_current_tax_reference():
    """Catches a blank optional Seu Número blocking cancellation of another N in the same lot."""
    original = current_taxes(current_tax_payment("17", ""), current_tax_payment("17", "gps-2"))

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=("gps-2",), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == () and result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][17:37] == "gps-2".ljust(20)


def test_cancellation_reissues_current_gps_with_nit_registration():
    """Catches reuse of the return parser, which only accepts CPF/CNPJ for settlement."""
    original = current_taxes(GpsPayment(
        "2100", "NIT_PIS_PASEP", "12345678901", "Segurado", "112026", Decimal("12.34"), Decimal("0"),
        Decimal("0"), date(2026, 12, 15), "gps-nit", "",
    ))

    result = SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=("gps-nit",), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == () and result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][14:17] == "999"


def test_cancellation_rejects_current_tax_with_physical_complement():
    """Catches B/W/Z after N being silently carried into an exclusion file."""
    original = current_taxes(current_tax_payment("17", "gps-1"), current_tax_payment("17", "gps-2"))
    rows = original.content.decode("ascii").splitlines()
    rows[3] = changed(rows[3], 13, "B")

    result = SicrediPagForGenerator().generate_cancellation(
        content(rows), payer_references=("gps-1",), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert result.content is None and result.errors


@pytest.mark.parametrize("mutate", [
    lambda rows: [changed(rows[0], 163, "082"), *rows[1:]],
    lambda rows: [rows[0], changed(rows[1], 11, "21"), *rows[2:]],
    lambda rows: [*rows[:2], changed(rows[2], 14, "999"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 230, "BD"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 37, "BANCO"), *rows[3:]],
    lambda rows: [*rows[:2], changed(rows[2], 132, "16"), *rows[3:]],
    lambda rows: [*rows[:-2], changed(rows[-2], 23, "000000000000000001233"), rows[-1]],
])
def test_cancellation_rejects_invalid_current_tax_origin(mutate):
    original = current_taxes(current_tax_payment("17", "gps-1"))

    result = SicrediPagForGenerator().generate_cancellation(
        content(mutate(original.content.decode("ascii").splitlines())), payer_references=("gps-1",),
        last_file_sequence=78, generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert result.content is None and result.errors


@pytest.fixture(params=["A", "J"])
def original(request, remittance, boleto):
    account = request.param == "A"
    item = remittance.payments[0] if account else boleto
    amount = "amount" if account else "payment_amount"
    key = "reference" if account else "payer_reference"
    payments = tuple(replace(item, **{key: ref, amount: Decimal(value)})
                     for ref, value in (("doc-01", "12.25"), ("doc-02", "12.24"), ("doc-03", "12.23")))
    lines = SicrediPagForGenerator().generate(replace(remittance, payments=payments)).content.decode().splitlines()
    lines[0] = changed(lines[0], 163, "089")
    lines[1] = changed(lines[1], 13, "045" if account else "040")
    for index in range(3, len(lines)-2, 2):
        if account:
            lines[index] = changed(lines[index], 32, "ENDERECO ORIGINAL")
        else:
            lines[index-1] = changed(lines[index-1], 182, lines[index-1][182:202].lower())
            lines[index] = changed(lines[index], 15, "00")
    lines[-2] = changed(lines[-2], 59, " " * 6)
    return lines


def cancel(lines, **changes):
    options = dict(payer_references=("doc-03", "doc-01"), last_file_sequence=80,
                   generated_at=datetime(2026, 12, 11, 16, 30, 2))
    return SicrediPagForGenerator().generate_cancellation(content(lines), **(options | changes))


def test_reissues_selected_original_pairs_in_bank_order(original):
    result = cancel(original)
    assert result.errors == ()
    out = result.content.decode("latin-1").splitlines()
    assert len(out) == 8 and all(len(line) == 240 for line in out)
    assert out[0] == changed(original[0], 143, "11122026163002000081")
    assert out[1] == original[1]
    assert out[2] == changed(original[2], 14, "999")
    assert out[3] == original[3]
    assert out[4] == changed(changed(original[6], 8, "00003"), 14, "999")
    assert out[5] == changed(original[7], 8, "00004")
    assert out[-2] == changed(original[-2], 17, "000006" + f"{2448:018d}")
    assert out[-1] == changed(original[-1], 23, "000008")


@pytest.mark.parametrize("micros", [0, 999999])
def test_cancellation_must_serialize_a_later_second(original, micros):
    instant = datetime.strptime(original[0][143:157], "%d%m%Y%H%M%S")
    result = cancel(original, generated_at=instant.replace(microsecond=micros))
    assert result.content is None and result.errors[0].field == "generated_at"


def test_cancellation_preserves_accepted_bank_debit_marker(original):
    original[1] = changed(original[1], 222, "01")
    result = cancel(original, generated_at=datetime(2026, 12, 10, 9, 5, 4))
    assert result.errors == ()
    assert result.content.decode().splitlines()[1] == original[1]
    for pos, value in [(222, "02"), (224, "X"), (239, "X")]:
        assert cancel([original[0], changed(original[1], pos, value), *original[2:]]).content is None


@pytest.mark.parametrize("options", [
    {"payer_references": ()}, {"payer_references": ("missing",)}, {"payer_references": ("doc-01", "doc-01")},
    {"payer_references": ("",)}, {"payer_references": "doc-01"}, {"last_file_sequence": 77},
    {"last_file_sequence": 999999}, {"last_file_sequence": True}, {"generated_at": "11122026"},
])
def test_rejects_ambiguous_selection_or_sequence(original, options):
    result = cancel(original, **options)
    assert result.content is None and result.errors


@pytest.mark.parametrize("line,pos,value", [
    (0,142,"2"), (0,163,"082"), (1,13,"042"), (1,11,"45"), (1,11,"47"), (1,32,"X"),
    (2,14,"999"), (2,230,"BD"), (3,8,"00001"), (-2,17,"000001"), (-2,23,"9"), (-1,23,"000009"),
])
def test_rejects_mismatched_or_nonoriginal_file(original, line, pos, value):
    original[line] = changed(original[line], pos, value)
    result = cancel(original)
    assert result.content is None and result.errors


def test_rejects_ambiguous_references_and_noncurrent_complements(original):
    account = original[2][13] == "A"
    offset, bank_offset = (73, 134) if account else (182, 202)
    for line, start, value in [(4, offset, "doc-01".ljust(20)), (2, bank_offset, "123"), (3, 15, "01")]:
        rows = original.copy()
        rows[line] = changed(rows[line], start, value)
        result = cancel(rows)
        assert result.content is None and result.errors


def test_other_bank_ted_or_boleto_changes_only_original_movement(original):
    account = original[2][13] == "A"
    original[1] = changed(original[1], 11, "41" if account else "31")
    for index in range(2, len(original)-2, 2):
        original[index] = changed(original[index], 17, "018001" if account else "001")
        if account:
            original[index] = changed(original[index], 219, "00001")
    assert cancel(original).errors == ()


def test_rejects_malformed_detail_profile_and_ambiguous_reference_padding(original):
    account = original[2][13] == "A"
    for idx, pos, value in [
            (0, 102, "OUTRO"), (-1, 29, "999999"), (0, 190, "X"), (0, 151, "326060"), (3, 69, "Ç"),
            (4, 73 if account else 182, " doc-01".ljust(20)),
            (2 if account else 3, 154 if account else 131, "123" if account else "https://pix.example/01"),
    ]:
        rows = original.copy()
        rows[idx] = changed(rows[idx], pos, value)
        assert cancel(rows).content is None


def test_limit_counts_original_payments_not_physical_records(original):
    account = original[2][13] == "A"
    pos = 73 if account else 182
    details = []
    for index in range(10000):
        main = changed(original[2], pos, f"REF-{index}".ljust(20))
        details.extend((changed(main, 8, f"{2*index+1:05d}"), changed(original[3], 8, f"{2*index+2:05d}")))
    tail = changed(original[-2], 17, "020002" + f"{1225*10000:018d}")
    trailer = changed(original[-1], 23, "020004")
    rows = [*original[:2], *details, tail, trailer]
    assert cancel(rows, payer_references=("REF-9999",)).errors == ()
    extra = [changed(details[-2], 8, "20001"), changed(details[-1], 8, "20002")]
    assert cancel([*rows[:-2], *extra, changed(tail, 17, "020004" + f"{1225*10001:018d}"),
                   changed(trailer, 23, "020006")], payer_references=("REF-9999",)).content is None
