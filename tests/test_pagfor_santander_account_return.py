from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "2123456780001950033012300000000045600123 0000000078912 Empresa"
REFERENCE = "Empresa1234567890ABC"
OUR_NUMBER = "Banco1234567890ABCDE"


def detail(sequence=1, lot=1, **changes):
    fields = {
        1: f"033{lot:04d}3{sequence:05d}A00000003300123 0000000078912 ",
        44: "Favorecida12345678901234567890",
        74: REFERENCE,
        94: "10122026BRL" + "0" * 15 + f"{12345:015d}",
        135: OUR_NUMBER,
        155: "10122026",
        163: f"{12345:015d}",
        230: "000",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def auth(sequence=2, lot=1, codes="00", filler=" "):
    return record((1, f"033{lot:04d}3{sequence:05d}Z"), (15, "A" * 64),
                  (79, "0" + "P" * 24), (104, filler), (231, codes))


def make_batch(*rows, lot=1, service="20", form="01", codes="", total=12345):
    return (
        record((1, f"033{lot:04d}1C{service}{form}031"), (18, ORIGIN)),
        *rows,
        record((1, f"033{lot:04d}5"), (18, f"{len(rows) + 2:06d}{total:018d}" + "0" * 18 + "000321"),
               (231, codes)),
    )


def payment_account_complement(sequence=3, lot=1, number="00000000000000004567"):
    return record((1, f"033{lot:04d}3{sequence:05d}C   "), (18, "0" * 110), (128, number))


def retention_complement(sequence=3, lot=1, income_tax=123, payment_account="CRED-RET-01"):
    return record(
        (1, f"033{lot:04d}3{sequence:05d}C   "),
        (18, f"{income_tax:015d}{456:015d}{789:015d}{1011:015d}{1213:015d}"),
        (93, "00321Z000000000654YX"), (113, f"{1415:015d}"), (128, payment_account.ljust(20)),
    )


def make_file(*batches, operation="2", version="060", codes="", count=None):
    rows = [row for batch in batches for row in batch]
    return b"\r\n".join([
        record((1, "03300000"), (18, ORIGIN), (143, operation + "11122026123000000008" + version), (231, codes)),
        *rows,
        record((1, "03399999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}")),
    ]) + b"\r\n"


def test_a_and_z_use_santander_offsets_and_independent_physical_sequences():
    first_batch = make_batch(detail(), auth(), detail(3, p135="OutroNumero".ljust(20)), total=24690)
    second_batch = make_batch(detail(lot=2, p135="MaisUmNumero".ljust(20)), lot=2)
    content = make_file(first_batch, second_batch)
    returned = pagfor.parse_santander_account_return(content, production=True)
    assert returned.file_version == "060"
    assert returned.file_sequence == 8
    assert returned.generated_on == date(2026, 12, 11)
    first, second = returned.batches[0].payments
    assert first.beneficiary_name == "Favorecida12345678901234567890"
    assert first.payer_reference == REFERENCE and first.our_number == OUR_NUMBER
    assert first.scheduled_date == first.effective_date == date(2026, 12, 10)
    assert first.scheduled_amount == first.effective_amount == Decimal("123.45")
    assert first.authentication.code == "A" * 64 and first.authentication.protocol == "0" + "P" * 24
    assert first.is_settled and second.is_settled and second.authentication is None
    assert (first.sequence, first.authentication.sequence, second.sequence) == (1, 2, 3)
    assert returned.batches[0].debit_notice == "000321"
    assert returned.batches[1].payments[0].sequence == 1 and returned.batches[1].payments[0].is_settled


def test_repeated_nosso_numero_in_separate_batches_keeps_both_for_review():
    content = make_file(make_batch(detail()), make_batch(detail(lot=2, p74="OutraReferencia".ljust(20)), lot=2))
    returned = pagfor.parse_santander_account_return(content, production=True)
    first, second = (batch.payments[0] for batch in returned.batches)
    assert first.our_number == second.our_number == OUR_NUMBER
    assert first.payer_reference != second.payer_reference
    assert not first.is_settled and not second.is_settled


@pytest.mark.parametrize("row", [
    detail(p231="00PA"), detail(p231="BD"), detail(p15="300"), detail(p135="0" * 20),
    detail(p155="12122026"), detail(p163="0" * 15), detail(p163=f"{12000:015d}"), detail(p21="001"),
])
def test_unconfirmed_a_is_preserved_without_settlement(row):
    payment = pagfor.parse_santander_account_return(make_file(make_batch(row)), production=True).batches[0].payments[0]
    assert not payment.is_settled


@pytest.mark.parametrize("digit", [" ", "!", "é"])
def test_credit_account_requires_a_printable_bank_check_digit(digit):
    payment = pagfor.parse_santander_account_return(make_file(make_batch(detail(p42=digit))),
                                                    production=True).batches[0].payments[0]
    assert payment.beneficiary_account[18] == digit and not payment.is_settled


@pytest.mark.parametrize("kind,document,settled", [
    ("0", "0" * 14, True), ("0", " " * 14, True), ("0", "12345678000195", False),
    ("1", "00012345678909", True), ("1", "12345678000195", False), ("1", "0" * 14, False),
    ("2", "ABCDEF12345678", False), ("2", "0" * 14, False), ("2", "123456780001XX", False),
    ("3", "12345678000195", False), (" ", " " * 14, False),
])
def test_credit_beneficiary_b_respects_document_type_and_keeps_raw_data(kind, document, settled):
    receiver = record((1, "0330001300002B"), (18, kind + document))
    item = pagfor.parse_santander_account_return(make_file(make_batch(detail(), receiver)),
                                                 production=True).batches[0].payments[0]
    assert (item.beneficiary_document_type, item.beneficiary_document) == (kind, document)
    assert item.raw_b_complement == receiver[14:].decode("latin-1")
    assert item.is_settled is settled


def test_credit_return_keeps_repeated_b_complements_for_manual_reconciliation():
    first_b = record((1, "0330001300002B"), (18, "100052998224725"))
    second_b = record((1, "0330001300003B"), (18, "212345678000195"))
    item = pagfor.parse_santander_account_return(
        make_file(make_batch(detail(), first_b, second_b, auth(4))), production=True,
    ).batches[0].payments[0]

    assert item.raw_b_complement == first_b[14:].decode("latin-1")
    assert item.raw_b_complements == (first_b[14:].decode("latin-1"), second_b[14:].decode("latin-1"))
    assert item.authentication.sequence == 4
    assert not item.is_settled


@pytest.mark.parametrize("zrow", [auth(codes="PA"), auth(filler="X")])
def test_z_conflicts_block_settlement_and_preserve_authentication(zrow):
    payment = pagfor.parse_santander_account_return(make_file(make_batch(detail(), zrow)),
                                                    production=True).batches[0].payments[0]
    assert payment.authentication is not None and not payment.is_settled


def test_preview_envelope_occurrences_and_wrong_total_are_manual():
    batch = make_batch(detail())
    assert not pagfor.parse_santander_account_return(make_file(batch)).batches[0].payments[0].is_settled
    for content in (make_file(batch, codes="RJ"), make_file(make_batch(detail(), codes="RJ")),
                    make_file(make_batch(detail(), total=12346))):
        assert not pagfor.parse_santander_account_return(content, production=True).batches[0].payments[0].is_settled


def test_ted_reads_its_b_before_optional_z_and_requires_document_for_settlement():
    ted = detail(p18="018001")
    receiver = record((1, "0330001300002B"), (18, "212345678000195"))
    payment = pagfor.parse_santander_account_return(make_file(make_batch(ted, receiver, auth(3), form="03")),
                                                    production=True).batches[0].payments[0]
    assert payment.beneficiary_document == "12345678000195"
    assert payment.authentication.sequence == 3 and payment.is_settled
    missing = pagfor.parse_santander_account_return(make_file(make_batch(ted, auth(), form="03")),
                                                    production=True).batches[0].payments[0]
    assert not missing.is_settled


def test_order_payment_return_reads_a_b_z_for_manual_reconciliation_only():
    order = detail(p18="000033", p24="00000 " + "0" * 12 + "  ")
    receiver = record((1, "0330001300002B"), (18, "100001234567890"))
    returned = pagfor.parse_santander_account_return(
        make_file(make_batch(order, receiver, auth(3), form="10")), production=True,
    )

    batch = returned.batches[0]
    payment, = batch.payments
    assert batch.service == "20" and batch.form == "10"
    assert payment.clearing_house == "000" and payment.beneficiary_bank == "033"
    assert payment.beneficiary_account == "00000 " + "0" * 12 + "  "
    assert payment.beneficiary_document == "00001234567890"
    assert payment.authentication.sequence == 3
    assert payment.raw_b_complement == receiver[14:].decode("latin-1")
    assert not payment.is_settled


def test_ted_payment_account_return_reads_c23_and_preserves_c_without_settlement():
    ted = detail(p18="018001", p24="00000 " + "0" * 12 + "  ")
    receiver = record((1, "0330001300002B"), (18, "212345678000195"))
    c = payment_account_complement()
    returned = pagfor.parse_santander_account_return(
        make_file(make_batch(ted, receiver, c, auth(4), service="23", form="03")), production=True,
    )

    batch = returned.batches[0]
    payment, = batch.payments
    assert batch.service == "23" and batch.form == "03"
    assert payment.credited_payment_account == "00000000000000004567"
    assert payment.raw_c_complement == c[14:].decode("latin-1")
    assert payment.authentication.sequence == 4
    assert not payment.is_settled


def test_ted_payment_account_return_allows_the_optional_b_to_be_omitted():
    ted = detail(p18="018001", p24="00000 " + "0" * 12 + "  ")
    c = payment_account_complement(sequence=2)
    returned = pagfor.parse_santander_account_return(
        make_file(make_batch(ted, c, auth(3), service="23", form="03")), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.raw_b_complement is None and payment.raw_b_complements == ()
    assert payment.raw_c_complement == c[14:].decode("latin-1")
    assert payment.authentication.sequence == 3
    assert not payment.is_settled


@pytest.mark.parametrize("rows", [
    lambda: (detail(p18="018001"), record((1, "0330001300002B"), (18, "212345678000195"))),
    lambda: (detail(p18="018001"), payment_account_complement(sequence=2),
             record((1, "0330001300003B"), (18, "212345678000195"))),
])
def test_ted_payment_account_return_requires_b_and_c_in_order(rows):
    with pytest.raises(ValueError):
        pagfor.parse_santander_account_return(make_file(make_batch(*rows(), service="23", form="03")))


def test_ted_payment_account_return_rejects_invalid_sequence_or_route():
    ted = detail(p18="018001")
    receiver = record((1, "0330001300002B"), (18, "212345678000195"))
    invalid_sequence = make_file(make_batch(ted, receiver, payment_account_complement(sequence=2), service="23", form="03"))
    invalid_form = make_file(make_batch(ted, receiver, payment_account_complement(), service="23", form="01"))

    for content in (invalid_sequence, invalid_form):
        with pytest.raises(ValueError):
            pagfor.parse_santander_account_return(content)


def test_ted_conventional_return_keeps_c20_service_and_has_no_c_complement():
    returned = pagfor.parse_santander_account_return(make_file(make_batch(detail())))
    batch = returned.batches[0]
    payment, = batch.payments

    assert batch.service == "20"
    assert payment.credited_payment_account is None and payment.raw_c_complement is None


def test_c20_retention_return_reads_repeated_c_for_manual_reconciliation():
    """Cobre o C genérico da remessa de retenções sem confundi-lo com conta de pagamento."""
    receiver = record((1, "0330001300002B"), (18, "100001234567890"))
    first_c = retention_complement()
    second_c = retention_complement(sequence=4, income_tax=200, payment_account="CRED-RET-02")
    returned = pagfor.parse_santander_account_return(
        make_file(make_batch(detail(), receiver, first_c, second_c)), production=True,
    )

    payment, = returned.batches[0].payments
    assert [(retention.sequence, retention.income_tax, retention.service_tax, retention.social_security)
            for retention in payment.retentions] == [
        (3, Decimal("1.23"), Decimal("4.56"), Decimal("14.15")),
        (4, Decimal("2"), Decimal("4.56"), Decimal("14.15")),
    ]
    assert payment.credited_payment_account is None and payment.raw_c_complement is None
    assert payment.raw_c_complements == (first_c[14:].decode("latin-1"), second_c[14:].decode("latin-1"))
    assert not payment.is_settled


def test_c20_retention_return_rejects_c_before_b():
    """Cobre a ordem física A/B/C que o escritor Santander produz."""
    c = retention_complement(sequence=2)
    receiver = record((1, "0330001300003B"), (18, "100001234567890"))

    with pytest.raises(ValueError):
        pagfor.parse_santander_account_return(make_file(make_batch(detail(), c, receiver)))


@pytest.mark.parametrize("form,route,digit,settled", [
    ("03", "018001", "0", True),
    ("03", "018001", "X", False),
    ("03", "810001", "x", False),
    ("01", "000033", "X", True),
    ("05", "000033", "X", True),
])
def test_ted_requires_numeric_credit_account_digit(form, route, digit, settled):
    receiver = record((1, "0330001300002B"), (18, "212345678000195"))
    content = make_file(make_batch(detail(p18=route, p42=digit), receiver, form=form))
    item = pagfor.parse_santander_account_return(content, production=True).batches[0].payments[0]
    assert item.beneficiary_account[18] == digit
    assert item.is_settled is settled


@pytest.mark.parametrize("chamber,bank,indicator,settled", [
    ("018", "001", "N", True), ("810", "001", "N", True), ("810", "001", " ", True),
    ("018", "001", "S", False), ("810", "001", "S", False), ("018", "001", "J", False),
    ("810", "001", "X", False), ("888", "000", "N", False), ("888", "000", "S", False),
])
def test_ted_automatic_settlement_requires_a_confirmed_ordinary_chamber_and_indicator(chamber, bank, indicator, settled):
    receiver = record((1, "0330001300002B"), (18, "212345678000195"), (232, indicator + "12345678"))
    content = make_file(make_batch(detail(p18=chamber + bank), receiver, form="03"))
    item = pagfor.parse_santander_account_return(content, production=True).batches[0].payments[0]
    assert item.raw_b_complement == receiver[14:].decode("latin-1")
    assert item.is_settled is settled


def test_pix_keeps_a_b_z_for_manual_reconciliation():
    pix = detail(p18="009001")
    receiver = record((1, "0330001300002B02"), (18, "212345678000195"), (128, "pix@exemplo.org"))
    payment = pagfor.parse_santander_account_return(make_file(make_batch(pix, receiver, auth(3), form="45")),
                                                    production=True).batches[0].payments[0]
    assert payment.raw_b_complement == receiver[14:].decode()
    assert payment.authentication.sequence == 3 and not payment.is_settled


@pytest.mark.parametrize("content", [
    make_file(make_batch(detail()), operation="1"), make_file(make_batch(detail()), version="061"),
    make_file(make_batch(detail()), count=9), make_file(), make_file(make_batch()),
    make_file(make_batch(auth(sequence=1), detail(sequence=2))),
    make_file(make_batch(detail(), auth(sequence=3))),
    make_file(make_batch(detail(), auth(), auth(sequence=3))),
])
def test_rejects_invalid_file_and_orphan_or_duplicate_z(content):
    with pytest.raises(ValueError):
        pagfor.parse_santander_account_return(content)
