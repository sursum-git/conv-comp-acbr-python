from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_sicredi_account_return import return_file, z
from test_pagfor_sicredi_current_taxes import COMPANY
from test_pagfor_sicredi_tax_return import batch, n


ALPHA = "12ABC34501DE35"
MOMENT = datetime(2026, 12, 10, 9, 5, 3)


def payments():
    return (
        pagfor.GpsPayment("2100", "CNPJ", "12345678000195", "Empresa", "112026",
                         Decimal("123.45"), Decimal("0"), Decimal("0"), date(2026, 12, 15), "GPS-1", ""),
        pagfor.DarfPayment("0561", "12345678000195", "Empresa", date(2026, 11, 30), "23",
                          Decimal("120"), Decimal("2.34"), Decimal("1.11"), date(2026, 12, 18),
                          date(2026, 12, 15), "DARF-1", ""),
        pagfor.DarfSimplesPayment("12345678000195", "Empresa", date(2026, 11, 30), Decimal("845.76"),
                                 Decimal("2.58"), Decimal("120"), Decimal("2.34"), Decimal("1.11"),
                                 date(2026, 12, 15), "SIMPLES-1", ""),
    )


@pytest.mark.parametrize("index,form", [(0, "17"), (1, "16"), (2, "18")])
def test_cnpj_alpha_requires_opt_in_and_supports_cancellation_and_return(index, form):
    generator = pagfor.SicrediPagForGenerator()
    original = payments()[index]
    field = "contributor_id" if form == "17" else "taxpayer_tax_id"
    payment = replace(original, **{field: ALPHA})
    remittance = pagfor.PaymentRemittance(COMPANY, 78, MOMENT, (payment,))
    options = {"concession_layout": "current_089_012"}
    assert generator.generate(remittance, **options).errors
    result = generator.generate(remittance, tax_profile="acbr_compatibility", **options)
    assert not result.errors
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[116:134] == "01" + ALPHA + form
    cancelled = generator.generate_cancellation(result.content, payer_references=(payment.payer_reference,),
                                                last_file_sequence=78, generated_at=MOMENT.replace(second=4))
    assert not cancelled.errors
    cancelled_detail = cancelled.content.decode("ascii").splitlines()[2]
    assert cancelled_detail[14:17] == "999" and cancelled_detail[17:] == detail[17:]
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((119, ALPHA), form=form), z(sequence=2), form=form)), production=True,
    ).batches[0].payments[0]
    assert returned.guide.registration_number == ALPHA and not returned.is_settled


def test_numeric_and_legacy_profile_and_multilot():
    generator = pagfor.SicrediPagForGenerator()
    gps, darf, _ = payments()
    numeric = pagfor.PaymentRemittance(COMPANY, 78, MOMENT, (gps,))
    options = {"concession_layout": "current_089_012"}
    assert generator.generate(numeric, **options).content == generator.generate(
        numeric, tax_profile="acbr_compatibility", **options,
    ).content
    alpha_gps, alpha_darf = replace(gps, contributor_id=ALPHA), replace(darf, taxpayer_tax_id=ALPHA)
    first = replace(numeric, payments=(alpha_gps,))
    second = replace(numeric, payments=(alpha_darf,))
    legacy = generator.generate(first, tax_profile="acbr_compatibility")
    assert not legacy.errors and legacy.content.splitlines()[2][118:132] == ALPHA.encode()
    multiple = generator.generate_batches((first, second), layout="current_089", channel="internet",
                                          tax_profile="acbr_compatibility")
    assert not multiple.errors
    assert [row[118:132] for row in multiple.content.splitlines() if row[7:8] == b"3"] == [ALPHA.encode()] * 2


def test_invalid_alpha_and_profile_are_rejected():
    generator = pagfor.SicrediPagForGenerator()
    gps = replace(payments()[0], contributor_id="12abc34501DE35")
    remittance = pagfor.PaymentRemittance(COMPANY, 78, MOMENT, (gps,))
    assert generator.generate(remittance, tax_profile="acbr_compatibility").errors
    assert generator.generate(remittance, tax_profile="outro").errors[0].field == "tax_profile"
