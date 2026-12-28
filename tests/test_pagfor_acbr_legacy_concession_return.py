from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from pagfor import (
    parse_inter_legacy_concession_return, parse_sicredi_legacy_concession_return,
)


@pytest.fixture(params=[
    (pagfor.InterPagForGenerator, "077", ("1", "9", "12345", "6"), "", parse_inter_legacy_concession_return),
    (pagfor.SicrediPagForGenerator, "748", ("1234", " ", "547", "6"), "0a42", parse_sicredi_legacy_concession_return),
])
def legacy(request):
    generator, bank, account, agreement, parser = request.param
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount(bank, *account), agreement)
    payment = pagfor.ConcessionPayment("82640000000112500000000000000000000000000001", "Agua Exemplo",
        date(2026, 12, 20), date(2026, 12, 15), Decimal("11.25"), "GUIA-1")
    remit = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0),
        (payment, replace(payment, payer_reference="GUIA-2")))
    info = pagfor.AcbrInformativeW(1, "1", "Primeiro", information_3="teste")
    result = pagfor.AcbrInformativeWGenerator(generator()).generate(remit, information=((info, info), (info,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    return rows, parser


def content(rows):
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def test_reads_legacy_w_groups_and_preserves_original_records(legacy):
    rows, parser = legacy
    result = parser(content(rows))
    batch, = result.batches
    first, second = batch.payments
    assert batch.total_amount == Decimal("22.50") and batch.total_amount_matches is True
    assert (first.payer_reference, second.payer_reference) == ("GUIA-1", "GUIA-2")
    assert [item.segment for item in first.complements] == ["W", "W"]
    assert first.raw_record == rows[2]
    assert [item.raw_record for item in first.complements] == rows[3:5]
    assert second.complements[0].raw_record == rows[6]
    assert first.is_settled is False and second.is_settled is False
    assert result.raw_header == rows[0] and batch.raw_trailer == rows[-2]


def test_keeps_monetary_mismatch_for_manual_review(legacy):
    rows, parser = legacy
    rows[-2] = rows[-2][:23] + "0" * 18 + rows[-2][41:]
    batch, = parser(content(rows)).batches
    assert batch.total_amount_matches is False
    assert all(not payment.is_settled for payment in batch.payments)


def test_associates_legacy_5_and_z_with_previous_o(legacy):
    rows, parser = legacy
    w = rows[3]
    rows[5:5] = [w[:13] + segment + w[14:] for segment in ("5", "Z")]
    for index, row in enumerate(rows[2:-2], 1):
        rows[index + 1] = row[:8] + f"{index:05d}" + row[13:]
    rows[-2] = rows[-2][:17] + f"{len(rows) - 2:06d}" + rows[-2][23:]
    rows[-1] = rows[-1][:23] + f"{len(rows):06d}" + rows[-1][29:]
    first, second = parser(content(rows)).batches[0].payments
    assert [item.segment for item in first.complements] == ["W", "W", "5", "Z"]
    assert len(second.complements) == 1 and first.is_settled is False


def test_rejects_orphan_complement_and_bad_physical_count(legacy):
    rows, parser = legacy
    bad = list(rows)
    bad[2] = bad[2][:13] + "W" + bad[2][14:]
    with pytest.raises(ValueError):
        parser(content(bad))
    bad = list(rows)
    bad[-2] = bad[-2][:17] + "000001" + bad[-2][23:]
    with pytest.raises(ValueError):
        parser(content(bad))


def test_rejects_wrong_versions_and_outgoing_file(legacy):
    rows, parser = legacy
    for index, start, replacement in ((0, 163, "999"), (1, 13, "999"), (0, 142, "1")):
        bad = list(rows)
        bad[index] = bad[index][:start] + replacement + bad[index][start + len(replacement):]
        with pytest.raises(ValueError):
            parser(content(bad))
