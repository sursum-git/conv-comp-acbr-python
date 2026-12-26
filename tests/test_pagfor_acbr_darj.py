from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D
import os
from pathlib import Path
import subprocess
import sys

import pagfor
import pytest

from pagfor import BankAccount, Company, DarfPayment, DarjPayment, PaymentRemittance
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_darj import _acbr_darj_batch_details, _require_acbr_darj_payments


DAY = date(2026, 12, 10)
CNPJ = "12345678000195"
DARJ = DarjPayment(
    "59", "01234567890", "José", "12345678", "ABC123", D("10.75"), D("0.22"), D("1.03"), D("0.34"),
    date(2026, 12, 20), "3", DAY, "", "",
)

_GENERATORS = (
    (pagfor.SantanderPagForGenerator, "033", "060", "030", "0" * 8 + " " * 20, False),
    (pagfor.BradescoPagForGenerator, "237", "089", "040", "0" * 8 + " " * 20, True),
    (pagfor.SicoobPagForGenerator, "756", "087", "012", "0" * 8 + "  " + "01" + " " * 16, True),
    (pagfor.CresolPagForGenerator, "133", "087", "012", "0" * 8 + "  " + "01" + " " * 16, True),
    (pagfor.SafraPagForGenerator, "422", "103", "000", "0" * 8 + " " * 20, True),
    (pagfor.CecredPagForGenerator, "085", "088", "045", "0" * 8 + " " * 20, True),
    (pagfor.UnicredCooperativaPagForGenerator, "136", "103", "042", "0" * 8 + " " * 20, True),
    (pagfor.HsbcPagForGenerator, "269", "020", "020", "0" * 8 + "  S" + " " * 17, False),
    (pagfor.InterPagForGenerator, "077", "103", "000", "0" * 8 + " " * 20, False),
    (pagfor.BanrisulPagForGenerator, "041", "107", "107", "0" * 8 + " " * 20, False),
)


def _remittance(bank: str, *payments: DarjPayment | DarfPayment) -> PaymentRemittance:
    agreement = {
        "033": "00331234000000000007", "237": "CONVENIO123", "756": "3984", "133": "CRESOL", "422": "SAFRA",
        "085": "CECRED", "136": "UNICRED", "269": "HSBC", "077": "", "041": "0042",
    }[bank]
    account = BankAccount(bank, "1234", "5" if bank != "033" else " ", "123456", "7")
    if bank == "041":
        account = replace(account, branch_digit="0")
    elif bank == "422":
        account = replace(account, account_type="000001")
    elif bank == "085":
        account = replace(account, branch_account_digit=" ")
    elif bank == "136":
        account = replace(account, branch_account_digit=" ")
    company = Company("Empresa", CNPJ, account, agreement)
    return PaymentRemittance(company, 11, datetime(2026, 12, 1, 9, 30), payments, test_mode=False)


def _generate(generator, bank: str, *payments: DarjPayment | DarfPayment, **options):
    return generator().generate(_remittance(bank, *payments), **options)


def test_acbr_darj_shared_details_use_generic_n8_with_blank_references():
    details, form, total = _acbr_darj_batch_details(
        (DARJ,), "033", mixed_message="DARJ exige lote exclusivo.",
    )

    detail, = details
    assert form == "21"
    assert total == 1234
    assert len(detail) == 240
    assert detail[:17] == "0330001300001N000"
    assert detail[17:57] == " " * 40
    assert detail[57:87] == "JOSE".ljust(30)
    assert detail[87:110] == "10122026" + "000000000001234"
    assert detail[110:116] == "0059  "
    assert detail[116:132] == "02" + "01234567890".zfill(14)
    assert detail[132:156] == "12345678" + "0000000000ABC123"
    assert detail[156:216] == (
        "000000000001075" + "000000000000022" + "000000000000103" + "000000000000034"
    )
    assert detail[216:240] == "20122026" + "000003" + " " * 10


def test_acbr_darj_shared_guard_rejects_mixed_batch_with_late_reference():
    other = DarfPayment(
        "561", "01234567890", "José", date(2026, 11, 30), "23", D("10"), D("0"), D("0"),
        date(2026, 12, 18), DAY, "DARF-200", "",
    )

    with pytest.raises(_InvalidField) as captured:
        _require_acbr_darj_payments((DARJ, other), mixed_message="DARJ exige lote exclusivo.")

    assert captured.value.field == "payments"
    assert captured.value.reference == "DARF-200"


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout", "batch_tail", "_supports_dda"), _GENERATORS)
def test_acbr_darj_profile_writes_the_source_envelope_and_n8(
    generator, bank, file_layout, batch_layout, batch_tail, _supports_dda,
):
    payment = replace(DARJ, payer_reference="DARJ-100", our_number="NOSSO-100")

    result = _generate(generator, bank, payment, darj_profile="acbr_compatibility")

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[:3] == bank
    assert header[163:166] == file_layout
    assert batch[:17] == f"{bank}00011C2221{batch_layout} "
    assert batch[212:240] == batch_tail
    assert detail[:57] == f"{bank}0001300001N000" + "DARJ-100".ljust(20) + "NOSSO-100".ljust(20)
    assert detail[110:240] == (
        "0059  0200001234567890123456780000000000ABC123"
        "00000000000107500000000000002200000000000010300000000000003420122026000003" + " " * 10
    )
    expected_subtotal = "000003   000000000001234" if bank == "269" else "000003000000000000001234"
    assert subtotal[17:41] == expected_subtotal
    assert trailer[17:29] == "000001000005"
    if bank == "756":
        assert trailer[41:240] == " " * 199


@pytest.mark.parametrize(("generator", "bank", "_file", "_layout", "_tail", "_supports_dda"), _GENERATORS)
def test_acbr_darj_profile_sequences_two_guides_and_supports_cnpj(
    generator, bank, _file, _layout, _tail, _supports_dda,
):
    second = replace(
        DARJ, taxpayer_tax_id=CNPJ, principal_amount=D("1.00"), monetary_update_amount=D("0"), mora_amount=D("0"),
        penalty_amount=D("0"), payer_reference="DARJ-200", our_number="",
    )

    result = _generate(generator, bank, DARJ, second, darj_profile="acbr_compatibility")

    assert result.errors == ()
    _, _, first, second_detail, subtotal, trailer, _ = result.content.decode("ascii").split("\r\n")
    assert first[8:17] == "00001N000"
    assert second_detail[8:17] == "00002N000"
    assert second_detail[17:57] == "DARJ-200".ljust(20) + " " * 20
    assert second_detail[116:132] == "01" + CNPJ
    expected_subtotal = "000004   000000000001334" if bank == "269" else "000004000000000000001334"
    assert subtotal[17:41] == expected_subtotal
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize(("generator", "bank", "_file", "_layout", "_tail", "_supports_dda"), _GENERATORS)
def test_acbr_darj_profile_is_explicit_and_validated(generator, bank, _file, _layout, _tail, _supports_dda):
    missing = _generate(generator, bank, DARJ)
    invalid = _generate(generator, bank, DARJ, darj_profile="manual")

    assert missing.content is None and missing.errors[0].field == "payments"
    assert invalid.content is None and invalid.errors[0].field == "darj_profile"


@pytest.mark.parametrize(("generator", "bank", "_file", "_layout", "_tail", "_supports_dda"), _GENERATORS)
def test_acbr_darj_profile_rejects_mixed_and_late_invalid_guides(generator, bank, _file, _layout, _tail, _supports_dda):
    other = DarfPayment(
        "561", "01234567890", "José", date(2026, 11, 30), "23", D("10"), D("0"), D("0"),
        date(2026, 12, 18), DAY, "DARF-200", "",
    )
    invalid = replace(DARJ, origin_document="X" * 17, payer_reference="DARJ-200")

    mixed = _generate(generator, bank, DARJ, other, darj_profile="acbr_compatibility")
    atomic = _generate(generator, bank, DARJ, invalid, darj_profile="acbr_compatibility")

    assert mixed.content is None and (mixed.errors[0].field, mixed.errors[0].reference) == ("payments", "DARF-200")
    assert atomic.content is None and (atomic.errors[0].field, atomic.errors[0].reference) == ("origin_document", "DARJ-200")


@pytest.mark.parametrize(("generator", "bank", "_file", "_layout", "_tail", "_supports_dda"), _GENERATORS)
def test_acbr_darj_profile_rejects_more_than_99999_guides(generator, bank, _file, _layout, _tail, _supports_dda):
    result = _generate(generator, bank, *((DARJ,) * 100000), darj_profile="acbr_compatibility")

    assert result.content is None and result.errors[0].field == "payments"


def test_banrisul_darj_profile_requires_darj_and_keeps_existing_tax_layout():
    darf = DarfPayment(
        "0561", "01234567890", "José", date(2026, 11, 30), "23", D("10"), D("0"), D("0"),
        date(2026, 12, 18), DAY, "DARF-200", "",
    )
    generator = pagfor.BanrisulPagForGenerator()

    rejected = generator.generate(_remittance("041", darf), darj_profile="acbr_compatibility")
    existing = generator.generate(_remittance("041", darf))

    assert rejected.content is None and rejected.errors[0].field == "payments"
    assert existing.errors == ()
    assert existing.content.decode("ascii").split("\r\n")[1][:17] == "04100011C2216012 "


@pytest.mark.parametrize("darj_first", [True, False])
def test_banrisul_darj_profile_rejects_mixed_guides_in_either_order(darj_first):
    darf = DarfPayment(
        "561", "01234567890", "José", date(2026, 11, 30), "23", D("10"), D("0"), D("0"),
        date(2026, 12, 18), DAY, "DARF-200", "",
    )
    payments = (DARJ, darf) if darj_first else (darf, DARJ)
    result = _generate(pagfor.BanrisulPagForGenerator, "041", *payments, darj_profile="acbr_compatibility")

    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize(("generator", "bank"), [
    (pagfor.BradescoPagForGenerator, "237"),
    (pagfor.SicoobPagForGenerator, "756"),
    (pagfor.CresolPagForGenerator, "133"),
    (pagfor.SafraPagForGenerator, "422"),
    (pagfor.CecredPagForGenerator, "085"),
    (pagfor.UnicredCooperativaPagForGenerator, "136"),
    (pagfor.InterPagForGenerator, "077"),
])
def test_acbr_darj_profile_rejects_dda(generator, bank):
    result = _generate(generator, bank, DARJ, darj_profile="acbr_compatibility", dda=True)

    assert result.content is None and result.errors[0].field == "dda"


@pytest.mark.parametrize(("script", "bank", "file_layout", "batch_layout", "batch_tail"), [
    ("generate_pagfor_santander.py", "033", "060", "030", "0" * 8 + " " * 20),
    ("generate_pagfor_bradesco.py", "237", "089", "040", "0" * 8 + " " * 20),
    ("generate_pagfor_sicoob.py", "756", "087", "012", "0" * 8 + "  " + "01" + " " * 16),
    ("generate_pagfor_cresol.py", "133", "087", "012", "0" * 8 + "  " + "01" + " " * 16),
    ("generate_pagfor_safra.py", "422", "103", "000", "0" * 8 + " " * 20),
    ("generate_pagfor_cecred.py", "085", "088", "045", "0" * 8 + " " * 20),
    ("generate_pagfor_unicred_cooperativa.py", "136", "103", "042", "0" * 8 + " " * 20),
    ("generate_pagfor_hsbc.py", "269", "020", "020", "0" * 8 + "  S" + " " * 17),
    ("generate_pagfor_inter.py", "077", "103", "000", "0" * 8 + " " * 20),
    ("generate_pagfor_banrisul.py", "041", "107", "107", "0" * 8 + " " * 20),
])
def test_acbr_darj_examples_write_source_compatible_n8(
    tmp_path, script, bank, file_layout, batch_layout, batch_tail,
):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / f"{bank}.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / script), "--darj-acbr", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = output.read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * 5
    assert records[0][:3] == bank.encode("ascii")
    assert records[0][163:166] == file_layout.encode("ascii")
    assert records[1][:17] == f"{bank}00011C2221{batch_layout} ".encode("ascii")
    assert records[1][212:240] == batch_tail.encode("ascii")
    assert records[2][13:14] == b"N"
    assert records[2][110:116] == b"0059  "
