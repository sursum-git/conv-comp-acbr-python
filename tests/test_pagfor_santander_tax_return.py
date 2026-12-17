from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_santander_boleto_return import COMPANY, content, detail, z


PAYER = "EMPRESA" * 2 + "000001"
OURS = "BANCO" * 4
CPF = "00052998224725"
CNPJ = "11222333000181"
DARF_AMOUNTS = f"{10000:015d}{2000:015d}{345:015d}"
GPS_AMOUNTS = f"{10000:015d}{2200:015d}{145:015d}"
N3_GROSS_REVENUE = f"{100000:015d}"
N3_PERCENTAGE = f"{123:07d}"


def n(*changes, form="16", seq=1, lot=1):
    if form == "16":
        tax = ("00170601" + CPF + "16" + "30112026" + "00000000000000123" + DARF_AMOUNTS + "18122026")
    elif form == "17":
        tax = "00210002" + CNPJ + "17" + "112026" + GPS_AMOUNTS
    elif form == "18":
        tax = "6106  01" + CNPJ + "18" + "30112026" + N3_GROSS_REVENUE + N3_PERCENTAGE + DARF_AMOUNTS + " " * 21
    else:
        renavam = "001234567890" if form == "26" else "000123456789"
        tax = "00000002" + CNPJ + form + "2026" + "123456789" + "SP" + "00001" + "ABC1234" + "5"
        tax += ("1" if form == "26" else "") + renavam
    return detail("N000", seq, lot, (18, PAYER), (38, OURS), (58, "CONTRIBUINTE"), (88, "15122026"),
                  (96, f"{12345:015d}"), (111, tax), (231, "00"), *changes)


def batch(*details, form="16", service="22", version="030", lot=1, total=12345, head=(), tail=()):
    return [record((1, f"033{lot:04}1C{service}{form}{version}"), (18, COMPANY), *head), *details,
            record((1, f"033{lot:04}5"), (18, f"{len(details)+2:06d}{total:018d}" + "0" * 18 + "000002"), *tail)]


def read(*parts, production=True, **options):
    return pagfor.parse_santander_tax_return(content(batch(*parts, **options)), production=production).batches[0].payments[0]


@pytest.mark.parametrize("form,kind,tax_id,amounts", [
    ("16", "01", CPF, (Decimal("100.00"), Decimal("20.00"), Decimal("3.45"))),
    ("17", "02", CNPJ, (Decimal("100.00"), Decimal("22.00"), Decimal("1.45"))),
])
def test_santander_tax_preserves_n_offsets_and_confirms_federal_tax(form, kind, tax_id, amounts):
    data = content(batch(n(form=form), z(seq=2), form=form))
    result = pagfor.parse_santander_tax_return(data, production=True)
    lot, = result.batches
    item, = lot.payments
    assert isinstance(result, pagfor.SantanderTaxReturn)
    assert (result.file_version, result.file_sequence, lot.service, lot.form, lot.version) == ("060", 22, "22", form, "030")
    assert lot.total_amount == item.payment_amount == Decimal("123.45") and lot.debit_notice == "000002"
    assert (item.payer_reference, item.our_number, item.taxpayer_name) == (PAYER, OURS, "CONTRIBUINTE")
    assert (item.tax_type, item.taxpayer_document_type, item.taxpayer_document) == (form, kind, tax_id)
    assert item.payment_date == date(2026,12,15) and item.tax_amounts == amounts
    assert item.authentication.sequence == 2 and item.authentication.protocol == "PROTOCOLO"
    assert item.is_settled and not pagfor.parse_santander_tax_return(data).batches[0].payments[0].is_settled
    if form == "16":
        assert item.tax_period == date(2026,11,30) and item.due_date == date(2026,12,18)
        assert item.tax_reference == "00000000000000123" and item.revenue_code == "001706"
    else:
        assert item.competence == "112026" and item.revenue_code == "002100"


def test_santander_tax_reads_acbr_n3_for_manual_conference_only():
    data = content(batch(n(form="18"), z(seq=2), form="18"))

    item = pagfor.parse_santander_tax_return(data, production=True).batches[0].payments[0]

    assert (item.tax_type, item.taxpayer_document_type, item.taxpayer_document) == ("18", "01", CNPJ)
    assert item.tax_period == date(2026, 11, 30)
    assert item.gross_revenue == Decimal("1000.00") and item.percentage == Decimal("1.23")
    assert item.tax_amounts == (Decimal("100.00"), Decimal("20.00"), Decimal("3.45"))
    assert not item.is_settled


def test_santander_tax_n3_never_settles_even_with_santander_document_indicator():
    item = read(n((117, "02"), form="18"), z(seq=2), form="18")

    assert item.tax_type == "18" and not item.is_settled


@pytest.mark.parametrize("form", ("22", "23", "24"))
def test_santander_gare_forms_are_read_for_manual_conference_only(form):
    guide = n(form=form)
    result = pagfor.parse_santander_tax_return(content(batch(guide, z(seq=2), form=form)), production=True)

    lot, = result.batches
    item, = lot.payments
    assert (lot.service, lot.form, lot.version, item.tax_type) == ("22", form, "030", form)
    assert item.raw_tax_data == guide[110:230].decode("latin-1")
    assert item.authentication.sequence == 2
    assert item.tax_amounts == () and item.vehicle is None
    assert not item.is_settled


@pytest.mark.parametrize("parts,opts", [
    ((n(),), {}), ((n(), z(seq=2)), {"version":"010"}), ((n(), z(seq=2)), {"total":12344}),
    ((n((231,"BD")), z(seq=2)), {}), ((n((231,"0002")), z(seq=2)), {}),
    ((n((15,"300")), z(seq=2)), {}), ((n((38," ABC".ljust(20))), z(seq=2)), {}),
    ((n((58," "*30)), z(seq=2)), {}), ((n((88,"01011900")), z(seq=2)), {}),
    ((n((88,"17122026")), z(seq=2)), {}), ((n((111,"000000")), z(seq=2)), {}),
    ((n((117,"02")), z(seq=2)), {}), ((n((119,"00000000000000")), z(seq=2)), {}),
    ((n((119,"00052998224726")), z(seq=2)), {}),
    ((n((119,"11222333000182"),form="17"), z(seq=2)), {"form":"17"}),
    ((n((117,"03" + "00012044567569"),form="17"), z(seq=2)), {"form":"17"}),
    ((n((143,"0"*17)), z(seq=2)), {}), ((n((205,"01011900")), z(seq=2)), {}),
    ((n((213,"X")), z(seq=2)), {}), ((n((160,f"{10001:015d}")), z(seq=2)), {}),
    ((n(form="17"), z(seq=2)), {}), ((n((135,"992026"),form="17"), z(seq=2)), {"form":"17"}),
    ((n(), z((104,"X"),seq=2)), {}), ((n(), z((231,"AJ"),seq=2)), {}),
    ((n(), z(seq=2)), {"tail":((60,"000000"),)}),
])
def test_santander_tax_keeps_unconfirmed_payments(parts, opts):
    item = read(*parts, **opts)
    assert item.raw_tax_data == parts[0][110:230].decode("latin-1")
    assert not item.is_settled


@pytest.mark.parametrize("form,service", [("25","22"), ("26","22"), ("27","22"), ("25","14"), ("26","14"), ("27","14")])
def test_santander_vehicle_forms_and_enquiries_remain_manual(form, service):
    item = read(n(form=form), z(seq=2), form=form, service=service)
    assert item.tax_type == form and item.vehicle.exercise == "2026"
    assert item.vehicle.renavam == "123456789" and item.vehicle.state == "SP"
    assert item.vehicle.new_renavam == ("001234567890" if form == "26" else "000123456789")
    assert item.vehicle.crlv_delivery == ("1" if form == "26" else None)
    assert item.vehicle.payment_option == "5" and not item.is_settled


def test_santander_tax_preserves_b_w_and_z_as_manual():
    b = detail("B", 2, 1, (18, "DADOS"))
    w1 = detail("W", 3, 1, (15, "0"))
    w2 = detail("W", 4, 1, (15, "0"))
    item = read(n(), b, w1, w2, z(seq=5))
    assert item.raw_b_complement == b.decode("latin-1")
    assert item.raw_w_complements == tuple(row.decode("latin-1") for row in (w1,w2))
    assert item.authentication.sequence == 5 and not item.is_settled


def test_santander_tax_deduplicates_underlying_document_across_lots():
    first = batch(n(), z(seq=2))
    second = batch(n((18,"OUTRO".ljust(20)), (38,"BANCO 2".ljust(20)), lot=2),
                   z((15,"RECIBO 2".ljust(64)), (79,"PROTOCOLO 2".ljust(25)),seq=2,lot=2),lot=2)
    result = pagfor.parse_santander_tax_return(content(first,second),production=True)
    assert [lot.payments[0].is_settled for lot in result.batches] == [False,False]


@pytest.mark.parametrize("lot", [batch(), batch(z(seq=1)), batch(n(), z(seq=3)), batch(n(), z(seq=2), z(seq=3)),
                               batch(n(), z(seq=2), detail("W",3,1)), batch(n(), detail("O",2,1)),
                               batch(n(form="18"), form="18", version="010"), batch(n(form="22"), form="22", version="010"),
                               batch(n(), service="14"), batch(n(),version="040")])
def test_santander_tax_rejects_bad_structure(lot):
    with pytest.raises(ValueError):
        pagfor.parse_santander_tax_return(content(lot))
