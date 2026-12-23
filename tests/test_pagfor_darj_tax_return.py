from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


_PROFILES = {
    "237": ("040", "  ", pagfor.parse_bradesco_tax_return),
    "033": ("030", "  ", pagfor.parse_santander_tax_return),
    "756": ("012", "01", pagfor.parse_sicoob_tax_return),
}
_REVENUE = "0059  "
_REGISTRATION = "00052998224725"
_STATE_REGISTRATION = "12345678"
_ORIGIN_DOCUMENT = "0000000000ABC123"


def _n8_payload(*, period_or_installment="000003", due_date="20122026", values=(1075, 22, 103, 34)):
    principal, update, mora, penalty = values
    return (
        _REVENUE + "02" + _REGISTRATION + _STATE_REGISTRATION + _ORIGIN_DOCUMENT
        + "".join(f"{value:015d}" for value in (principal, update, mora, penalty))
        + due_date + period_or_installment
    )


def _n8(bank, *, sequence=1, lot=1, amount=1234, payload=None, occurrences="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}N000"),
        (18, "DARJ-100"),
        (38, "NOSSO-100"),
        (58, "CONTRIBUINTE"),
        (88, "10122026"),
        (96, f"{amount:015d}"),
        (111, payload or _n8_payload()),
        (231, occurrences),
    )


def _detail(bank, segment, sequence, *, lot=1, fields=()):
    return record((1, f"{bank}{lot:04d}3{sequence:05d}{segment}"), *fields)


def _b(bank, sequence, *, lot=1):
    return _detail(bank, "B", sequence, lot=lot, fields=((18, "DADOS COMPLEMENTARES"),))


def _w(bank, sequence, *, lot=1):
    return _detail(bank, "W", sequence, lot=lot, fields=((15, "COMPLEMENTO LIVRE"),))


def _z(bank, sequence, *, lot=1):
    return _detail(
        bank, "Z", sequence, lot=lot,
        fields=((15, "AUTENTICACAO".ljust(64)), (79, "PROTOCOLO".ljust(25)), (231, "00")),
    )


def _file_header(bank):
    if bank == "237":
        return record((1, "23700000"), (143, "21612202612000000004508901600"))
    if bank == "033":
        return record((1, "03300000"), (103, "BANCO SANTANDER"), (143, "21612202613450100002206001600"))
    return record((1, "75600000"), (103, "SICOOB"), (143, "21012202615310200000108701600"))


def _content(bank, *details, form="21", version=None, debit=None, total=1234, lot=1):
    expected_version, expected_debit, _reader = _PROFILES[bank]
    version = expected_version if version is None else version
    debit = expected_debit if debit is None else debit
    batch = [
        record((1, f"{bank}{lot:04d}1C22{form}{version}"), (223, debit)),
        *details,
        record((1, f"{bank}{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}")),
    ]
    rows = [_file_header(bank), *batch]
    rows.append(record((1, f"{bank}99999"), (18, f"000001{len(rows) + 1:06d}000000")))
    return b"\r\n".join(rows) + b"\r\n"


def _payment(bank, *details, production=True, **kwargs):
    return _PROFILES[bank][2](_content(bank, *details, **kwargs), production=production).batches[0].payments[0]


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_exposes_writer_layout_for_manual_conference(bank):
    """A wrong N8 offset or an automatic-settlement branch must fail this test."""
    payment = _payment(bank, _n8(bank), _z(bank, 2), production=True)

    assert isinstance(payment.darj, pagfor.DarjReturnGuide)
    assert payment.payment_date == date(2026, 12, 10)
    assert payment.payment_amount == Decimal("12.34")
    assert (
        payment.darj.revenue_code,
        payment.darj.registration_type,
        payment.darj.registration_number,
        payment.darj.state_registration,
        payment.darj.origin_document,
    ) == (_REVENUE, "02", _REGISTRATION, _STATE_REGISTRATION, _ORIGIN_DOCUMENT)
    assert (
        payment.darj.principal_amount,
        payment.darj.monetary_update_amount,
        payment.darj.mora_amount,
        payment.darj.penalty_amount,
    ) == (Decimal("10.75"), Decimal("0.22"), Decimal("1.03"), Decimal("0.34"))
    assert payment.darj.due_date == date(2026, 12, 20)
    assert payment.darj.period_or_installment == "000003"
    assert payment.authentication is not None
    assert payment.is_settled is False


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_keeps_period_or_installment_raw_when_it_is_not_a_competence(bank):
    """A decoder that coerces every six-digit period to a date must fail this test."""
    payment = _payment(bank, _n8(bank, payload=_n8_payload(period_or_installment="999999")), production=True)

    assert payment.darj.period_or_installment == "999999"
    assert payment.is_settled is False


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_preserves_supported_b_w_z_complements(bank):
    """Dropping a physical N8 complement must fail this test."""
    b, w, z = _b(bank, 2), _w(bank, 3), _z(bank, 4)
    payment = _payment(bank, _n8(bank), b, w, z, production=True)

    assert payment.raw_b_complement == b.decode("latin-1")
    if bank == "756":
        assert len(payment.tax_complements) == 1
        assert payment.tax_complements[0].raw_fields.startswith("COMPLEMENTO LIVRE")
    else:
        assert payment.raw_w_complements == (w.decode("latin-1"),)
    assert payment.authentication is not None
    assert payment.is_settled is False


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_without_receipt_is_still_available_for_conference(bank):
    """Requiring Z for an N8 read would lose a usable pending return."""
    payment = _payment(bank, _n8(bank), production=True)

    assert payment.darj.origin_document == _ORIGIN_DOCUMENT
    assert payment.authentication is None
    assert payment.is_settled is False


@pytest.mark.parametrize(("bank", "options"), [
    ("237", {"version": "012"}),
    ("237", {"debit": "01"}),
    ("033", {"version": "010"}),
    ("033", {"debit": "01"}),
    ("756", {"debit": "  "}),
])
def test_darj_n8_rejects_a_wrong_bank_profile(bank, options):
    """Accepting a form-21 envelope from another profile must fail this test."""
    with pytest.raises(ValueError):
        _payment(bank, _n8(bank), **options)


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_rejects_complement_after_receipt(bank):
    """A W after Z violates the physical N+B?+W*+Z? order."""
    with pytest.raises(ValueError):
        _payment(bank, _n8(bank), _z(bank, 2), _w(bank, 3))


def test_sicoob_keeps_b_exclusive_to_darj_n8():
    """Allowing B in the historical federal forms would widen their physical contract."""
    with pytest.raises(ValueError):
        _payment("756", _n8("756"), _b("756", 2), form="17")


@pytest.mark.parametrize("bank", tuple(_PROFILES))
def test_darj_n8_keeps_invalid_values_and_divergent_total_for_review(bank):
    """Rejecting a damaged N8 outright would prevent manual reconciliation."""
    payload = _n8_payload(due_date="31132026", values=(1075, 22, 103, 34))
    payment = _payment(bank, _n8(bank, amount=1235, payload=payload), production=True)

    assert payment.payment_amount == Decimal("12.35")
    assert payment.darj.due_date is None
    assert payment.darj.principal_amount == Decimal("10.75")
    assert payment.is_settled is False
