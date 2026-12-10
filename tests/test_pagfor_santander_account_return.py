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
        135: OUR_NUMBER + "10122026" + f"{12345:015d}",
        230: "000",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def auth(sequence=2, lot=1, codes="00", filler=" "):
    return record((1, f"033{lot:04d}3{sequence:05d}Z"), (15, "A" * 64),
                  (79, "0" + "P" * 24), (104, filler), (231, codes))


def make_batch(*rows, lot=1, form="01", codes="", total=12345):
    return (
        record((1, f"033{lot:04d}1C20{form}031"), (18, ORIGIN)),
        *rows,
        record((1, f"033{lot:04d}5"), (18, f"{len(rows) + 2:06d}{total:018d}" + "0" * 18 + "000321"),
               (231, codes)),
    )


def make_file(*batches, operation="2", version="060", codes="", count=None):
    rows = [row for batch in batches for row in batch]
    return b"\r\n".join([
        record((1, "03300000"), (18, ORIGIN), (143, operation + "11122026123000000008" + version), (231, codes)),
        *rows,
        record((1, "03399999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}")),
    ]) + b"\r\n"


def test_a_and_z_use_santander_offsets_and_independent_physical_sequences():
    content = make_file(make_batch(detail(), auth(), detail(3, p135="OutroNumero".ljust(20) + "10122026" + f"{12345:015d}"),
                                   total=24690), make_batch(detail(lot=2), lot=2))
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
    assert returned.batches[1].payments[0].sequence == 1


@pytest.mark.parametrize("row", [
    detail(p231="00PA"), detail(p231="BD"), detail(p15="300"), detail(p135="0" * 20),
    detail(p155="12122026"), detail(p163="0" * 15), detail(p163=f"{12000:015d}"), detail(p21="001"),
])
def test_unconfirmed_a_is_preserved_without_settlement(row):
    payment = pagfor.parse_santander_account_return(make_file(make_batch(row)), production=True).batches[0].payments[0]
    assert not payment.is_settled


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
