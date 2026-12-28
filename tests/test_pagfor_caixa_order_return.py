from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ACCOUNT = "0012340003000001335 "
ORIGIN = "201234567000189001234"


def change(row, start, value):
    return row[:start - 1] + value.encode("latin-1") + row[start - 1 + len(value):]


def a(sequence=1, reference="000028", occurrence="00"):
    return record(
        (1, f"10400013{sequence:05d}A0007001040001230001000004567 "),
        (44, "João Favorecido"),
        (74, reference),
        (93, "015122026BRL" + "0" * 15 + f"{12345:015d}"),
        (147, "01N1150015122026" + f"{12345:015d}"),
        (218, "00"),
        (230, "0" + occurrence),
    )


def b(sequence=2, document="100001234567890", beneficiary_code=""):
    return record(
        (1, f"10400013{sequence:05d}B"),
        (18, document),
        (128, "15122026" + "0" * 75),
        (211, beneficiary_code),
    )


def z(sequence=3):
    return record((1, f"10400013{sequence:05d}Z"), (79, "00000" + "1" * 20))


def batch(*details, number=1, total=12345, occurrences=""):
    return (
        record((1, f"104{number:04d}1C2010041"), (18, ORIGIN + "01009807"), (53, ACCOUNT), (231, occurrences)),
        *(row[:3] + f"{number:04d}".encode("latin-1") + row[7:] for row in details),
        record((1, f"104{number:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24)),
    )


def content(*batches, environment="P"):
    details = [row for batch_rows in batches for row in batch_rows]
    return b"\r\n".join([
        record((1, "10400000"), (18, ORIGIN + "07" + environment), (46, "0000"), (53, ACCOUNT),
               (143, "21612202612150000002208001600"), (226, "000")),
        *details,
        record((1, "10499999"), (18, f"{len(batches):06d}{len(details) + 2:06d}000000")),
    ]) + b"\r\n"


def test_caixa_order_return_reads_a_b_z_for_manual_reconciliation():
    result = pagfor.parse_caixa_order_return(content(batch(a(), b(), z())), production=True)

    item = result.batches[0].payments[0]
    assert (result.file_version, result.file_sequence, result.environment) == ("080", 22, "P")
    assert result.generated_on == date(2026, 12, 16)
    assert result.batches[0].form == "10"
    assert result.batches[0].total_amount == Decimal("123.45")
    assert item.payer_reference == "000028"
    assert item.beneficiary_document == "0001234567890".zfill(14)
    assert item.beneficiary_document_code == ""
    assert item.occurrences == ("00",)
    assert item.authentication.protocol == "00000" + "1" * 20
    assert not item.is_settled


@pytest.mark.parametrize("parser", [pagfor.parse_caixa_order_return, pagfor.parse_caixa_return])
def test_order_return_preserves_installment_fields_for_manual_reconciliation(parser):
    row = change(a(), 147, "03S20502")
    item = parser(content(batch(row, b(), z())), production=True).batches[0].payments[0]
    assert (item.installments, item.installment_block_indicator, item.installment_frequency,
            item.installment_day_or_period, item.installment) == ("03", "S", "2", "05", "02")
    assert not item.is_settled


@pytest.mark.parametrize("parser", [pagfor.parse_caixa_account_return, pagfor.parse_caixa_return])
def test_judicial_return_already_preserves_installment_fields(parser):
    row = change(change(a(), 18, "000000"), 147, "03S20502")
    rows = list(batch(row, b()))
    rows[0] = change(rows[0], 12, "71")
    item = parser(content(rows), production=True).batches[0].payments[0]
    assert (item.installments, item.installment_block_indicator, item.installment_frequency,
            item.installment_day_or_period, item.installment) == ("03", "S", "2", "05", "02")
    assert not item.is_settled


def test_caixa_order_return_rejects_a_non_op_clearing_house():
    payload = content(batch(change(a(), 18, "000"), b()))

    with pytest.raises(ValueError, match="câmara 700"):
        pagfor.parse_caixa_order_return(payload)


@pytest.mark.parametrize("details", [
    (a(),),
    (b(sequence=1), a(sequence=2)),
    (a(), b(), z(), z(sequence=4)),
])
def test_caixa_order_return_requires_b_and_a_physical_a_b_z_sequence(details):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_order_return(content(batch(*details)))


def test_caixa_order_return_rejects_divergent_trailer_total():
    with pytest.raises(ValueError, match="total financeiro"):
        pagfor.parse_caixa_order_return(content(batch(a(), b(), total=12346)))


def test_caixa_order_return_requires_commitment_01_in_the_batch_header():
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], 39, "02")

    with pytest.raises(ValueError, match="compromisso 01"):
        pagfor.parse_caixa_order_return(content(rows))


def test_caixa_order_return_accepts_a_b_without_receipt_z():
    item = pagfor.parse_caixa_order_return(content(batch(a(), b()))).batches[0].payments[0]

    assert item.authentication is None
    assert not item.is_settled


def test_caixa_order_return_reads_multiple_physical_batches():
    result = pagfor.parse_caixa_order_return(
        content(batch(a(reference="000028"), b(), number=1), batch(a(reference="000029"), b(), number=2))
    )

    assert [batch.number for batch in result.batches] == [1, 2]
    assert [batch.payments[0].payer_reference for batch in result.batches] == ["000028", "000029"]


@pytest.mark.parametrize("occurrence", ["BD", "00", "03", "02"])
def test_caixa_order_return_preserves_occurrences_and_beneficiary_code_without_settlement(occurrence):
    result = pagfor.parse_caixa_order_return(
        content(batch(a(occurrence=occurrence), b(beneficiary_code="COD-FAV-0001"), z())), production=True,
    )

    item = result.batches[0].payments[0]
    assert item.occurrences == (occurrence,)
    assert item.beneficiary_document_code == "COD-FAV-0001"
    assert not item.is_settled


@pytest.mark.parametrize("production", [False, True])
def test_caixa_order_return_never_confirms_settlement_without_homologated_matching(production):
    item = pagfor.parse_caixa_order_return(content(batch(a(), b(), z())), production=production).batches[0].payments[0]

    assert not item.is_settled
