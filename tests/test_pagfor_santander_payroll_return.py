from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


COMPANY = (
    "201234567000189"
    "00331234000000003984"
    "01234 "
    "00000000318"
    "9  "
    "Empresa".ljust(30)
)
REFERENCE = "Folha-2026-12".ljust(20)
OUR_NUMBER = "BancoFolha123".ljust(20)


def a(sequence=1, lot=1, **changes):
    fields = {
        1: f"033{lot:04d}3{sequence:05d}A00000003300123 0000000045678 ",
        44: "Empregado Exemplo".ljust(30),
        74: REFERENCE,
        94: "10122026BRL" + "0" * 15 + f"{12345:015d}",
        135: OUR_NUMBER,
        155: "10122026",
        163: f"{12345:015d}",
        230: "000",
        231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def b(sequence=2, lot=1, **changes):
    fields = {
        1: f"033{lot:04d}3{sequence:05d}B   ",
        18: "100052998224725",
        128: "10122026" + f"{12345:015d}",
        211: "0000",
        226: "00000",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def c(sequence=3, lot=1):
    return record((1, f"033{lot:04d}3{sequence:05d}C   "))


def payroll_batch(*details, lot=1, form="01", version="031", company=COMPANY, total=12345, codes=""):
    return (
        record((1, f"033{lot:04d}1C30{form}{version}"), (18, company), (231, codes)),
        *details,
        record((1, f"033{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18 + "000321"),
               (231, codes)),
    )


def payroll_file(*batches, codes="", count=None, density="00000"):
    rows = [row for batch in batches for row in batch]
    return b"\r\n".join((
        record((1, "03300000"), (18, COMPANY), (103, "BANCO SANTANDER".ljust(30)),
               (143, "211122026123000000008060" + density), (231, codes)),
        *rows,
        record((1, "03399999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}")),
    )) + b"\r\n"


@pytest.mark.parametrize("form", ("01", "05"))
def test_reads_santander_payroll_a_b_for_manual_reconciliation(form):
    returned = pagfor.parse_santander_payroll_return(payroll_file(payroll_batch(a(), b(), form=form)), production=True)

    batch, = returned.batches
    payment, = batch.payments
    assert returned.file_version == "060" and returned.file_sequence == 8
    assert returned.generated_on == date(2026, 12, 11)
    assert (batch.service, batch.form, batch.company_tax_id, batch.agreement_code) == (
        "30", form, "01234567000189", "00331234000000003984",
    )
    assert batch.debit_account == COMPANY[35:55] and batch.debit_notice == "000321"
    assert (payment.sequence, payment.payer_reference, payment.our_number) == (1, REFERENCE.rstrip(), OUR_NUMBER.rstrip())
    assert payment.scheduled_date == payment.effective_date == date(2026, 12, 10)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert payment.beneficiary_document_type == "1"
    assert payment.beneficiary_document == "00052998224725"
    assert payment.raw_b_complement == b()[14:].decode("latin-1")
    assert payment.authentication is None and not payment.is_settled


def test_dispatches_payroll_return_and_keeps_supplier_parser_separate():
    content = payroll_file(payroll_batch(a(), b(), form="05"))

    assert "parse_santander_payroll_return" in pagfor.__all__
    mixed = pagfor.parse_santander_return(content, production=True)

    batch, = mixed.batches
    assert isinstance(batch, pagfor.SantanderAccountReturnBatch)
    assert (batch.service, batch.form, batch.payments[0].is_settled) == ("30", "05", False)
    with pytest.raises(ValueError, match="C/20 ou C/23"):
        pagfor.parse_santander_account_return(content, production=True)

    with pytest.raises(ValueError, match="C/30/01 ou C/30/05"):
        pagfor.parse_santander_return(payroll_file(payroll_batch(a(), b()), density="01600"))


@pytest.mark.parametrize("details", [
    lambda: (a(),),
    lambda: (a(), b(), b(sequence=3)),
    lambda: (a(), c(sequence=2)),
    lambda: (a(), b(), c()),
    lambda: (a(), b(sequence=3)),
])
def test_rejects_missing_repeated_or_foreign_payroll_segments(details):
    with pytest.raises(ValueError):
        pagfor.parse_santander_payroll_return(payroll_file(payroll_batch(*details())))


@pytest.mark.parametrize("batch", [
    lambda: payroll_batch(a(), b(), form="03"),
    lambda: payroll_batch(a(), b(), version="030"),
    lambda: payroll_batch(a(), b(), company=COMPANY[:-1] + "X"),
])
def test_rejects_wrong_payroll_envelope_or_company_identity(batch):
    with pytest.raises(ValueError):
        pagfor.parse_santander_payroll_return(payroll_file(batch()))


def test_wrong_payroll_total_is_preserved_for_conference_without_settlement():
    returned = pagfor.parse_santander_payroll_return(payroll_file(payroll_batch(a(), b(), total=12346)), production=True)

    batch, = returned.batches
    assert batch.total_amount == Decimal("123.46")
    assert not batch.payments[0].is_settled


@pytest.mark.parametrize("production", (None, "yes", 1))
def test_requires_boolean_production_and_payroll_file_density(production):
    content = payroll_file(payroll_batch(a(), b()))

    with pytest.raises(TypeError, match="production"):
        pagfor.parse_santander_payroll_return(content, production=production)
    with pytest.raises(ValueError, match="cadastro e controles"):
        pagfor.parse_santander_payroll_return(payroll_file(payroll_batch(a(), b()), density="01600"))
