from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


COMPANY = "2AB345678000195" + "00331234000000123456" + "01234 0000000005476 " + "EMPRESA"
PAYER = "20AB345678000195" + "EMPRESA"
BENEFICIARY = "1000012345678901" + "LOJA DO SUL"
BARCODE = "03396166400000123451234567890123456789012345"
EXTERNAL = "34196166400000123451234567890123456789012345"


def detail(marker, sequence, lot, *fields):
    return record((1, f"033{lot:04}3{sequence:05}{marker}"), *fields)


def j(*fields, lot=1, seq=1):
    return detail("J000", seq, lot, (18, BARCODE), (62, "LOJA DO SUL"), (92, "18122026"),
                  (100, f"{12345:015}" + "0"*30), (145, "15122026" + f"{12345:015}" + "0"*15),
                  (183, "N"*20 + "B"*20 + "09"), (231, "00"), *fields)


def j52(*fields, lot=1, seq=2):
    return detail("J 0052", seq, lot, (20, PAYER), (76, BENEFICIARY), (132, "0"*16), *fields)


def b(*fields, lot=1, seq=3):
    return detail("B", seq, lot, (18, "100012345678901"), (128, "18122026"+f"{12345:015}"+"0"*60),
                  (211, "0000"), (226, "00000"), *fields)


def z(*fields, lot=1, seq=3):
    return detail("Z", seq, lot, (15, "RECIBO".ljust(64)), (79, "PROTOCOLO".ljust(25)), (231, "00"), *fields)


def batch(*details, lot=1, form="30", version="030", total=12345, head=(), tail=()):
    return [record((1, f"033{lot:04}1C20{form}{version}"), (18, COMPANY), *head), *details,
            record((1, f"033{lot:04}5"), (18, f"{len(details)+2:06}{total:018}"+"0"*18+"000002"), *tail)]


def content(*lots, head=(), tail=()):
    rows = [record((1, "03300000"), (18, COMPANY), (103, "BANCO SANTANDER"), (143, "21612202613450100002206001600"), *head)]
    for lot in lots:
        rows.extend(lot)
    return b"\r\n".join(rows + [record((1, "03399999"), (18, f"{len(lots):06}{len(rows)+1:06}"), *tail)])


def read(*parts, **kwargs):
    return pagfor.parse_santander_boleto_return(content(batch(*parts, **kwargs)), production=True).batches[0].payments[0]


@pytest.mark.parametrize("form,barcode", [("30", BARCODE), ("31", EXTERNAL)])
def test_santander_boleto_receipt_with_j52_b_and_z(form, barcode):
    item = read(j((18, barcode)), j52(), b(), z(seq=4), form=form)
    assert item.is_settled and item.payment_amount == item.title_amount == Decimal("123.45")
    assert item.payment_date == date(2026,12,15) and item.due_date == date(2026,12,18)
    assert (item.barcode, item.payer_reference, item.our_number) == (barcode, "N"*20, "B"*20)
    assert (item.j52.payer.registration_number, item.j52.beneficiary.name) == ("0AB345678000195", "LOJA DO SUL")
    assert item.raw_b_complement == b().decode("ascii")
    assert item.authentication.protocol == "PROTOCOLO" and item.authentication.sequence == 4
    assert read(j(), j52((20," "*56),(92," "*40)), z()).is_settled
    assert not pagfor.parse_santander_boleto_return(content(batch(j(),j52(),z()))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("parts,options", [
    ((j(),j52()), {}), ((j((231,"BD")),j52(),z()), {}), ((j((231,"00AJ")),j52(),z()), {}),
    ((j((15,"300")),j52(),z()), {}), ((j((183," DOC".ljust(20))),j52(),z()), {}),
    ((j((203," "*20)),j52(),z()), {}), ((j((18,EXTERNAL)),j52(),z()), {}),
    ((j((22,"0")),j52(),z()), {}), ((j((92,"17122026")),j52(),z()), {}),
    ((j((100,f"{100:015}")),j52(),z()), {}), ((j((145,"17122026")),j52(),z()), {}),
    ((j((223,"02")),j52(),z()), {}), ((j((225,"X")),j52(),z()), {}),
    ((j(),j52((16,"99")),z()), {}), ((j(),j52((20,BENEFICIARY.ljust(56))),z()), {}),
    ((j(),j52((36,"OUTRA".ljust(40))),z()), {}), ((j(),j52((92,"OUTRO".ljust(40))),z()), {}),
    ((j((62," LOJA DO SUL".ljust(30))),j52((92," LOJA DO SUL".ljust(40))),z()), {}),
    ((j(),j52((132,"2"+"0"*15+"AVALISTA")),z()), {}),
    ((j(),j52((76,"2"+"0"*15)),z()), {}), ((j(),j52((188,"X")),z()), {}),
    ((j(),j52(),b((18,"2")),z(seq=4)), {}), ((j(),j52(),b((232,"J")),z(seq=4)), {}),
    ((j(),j52(),z((15," RECIBO".ljust(64)))), {}), ((j(),j52(),z((104,"X"))), {}),
    ((j(),j52(),z((231,"02"))), {}), ((j(),j52(),z()), {"total":12346}),
    ((j(),j52(),z()), {"head":((71,"X"),)}), ((j(),j52(),z()), {"tail":((60,"000000"),)}),
])
def test_unconfirmed_items_remain_available(parts, options):
    item = read(*parts, **options)
    assert item.sequence == 1 and item.j52 is not None and not item.is_settled


@pytest.mark.parametrize("head,tail", [
    (((158,"000009"),),()), (((152,"250000"),),()), (((103,"OUTRO"),),()), (((172,"TESTE"),),()),
    (((231,"BD"),),()), ((),((30,"X"),)),
])
def test_file_controls(head, tail):
    result = pagfor.parse_santander_boleto_return(content(batch(j(),j52(),z()), head=head,tail=tail),production=True)
    assert not result.batches[0].payments[0].is_settled


@pytest.mark.parametrize("digit,settled", [(" ", True), ("0", True), ("X", True),
                                          ("\x01", False), ("\x7f", False), ("/", False)])
def test_agency_digit_in_matching_file_and_lot(digit, settled):
    fields = ((58, digit),)
    data = content(batch(j(), j52(), z(), head=fields), head=fields)
    result = pagfor.parse_santander_boleto_return(data, production=True)
    assert result.batches[0].debit_account[5] == digit
    assert result.batches[0].payments[0].is_settled is settled


@pytest.mark.parametrize("fields,settled", [
    (((192, "1" * 20),), True), (((191, "X"),), False), (((212, "X"),), False),
    (((167, "06250"),), True), (((167, "99999"),), False),
])
def test_file_header_density_and_company_use(fields, settled):
    data = content(batch(j(), j52(), z()), head=fields)
    item, = pagfor.parse_santander_boleto_return(data, production=True).batches[0].payments
    assert item.payer_reference == "N" * 20 and item.is_settled is settled


@pytest.mark.parametrize("key", ["barcode","our_number","reference","code","protocol"])
def test_collisions_between_lots(key):
    first = batch(j((183,"CLIENTE".ljust(20)),(203,"BANCO".ljust(20))),j52(),z())
    second = batch(j((18,BARCODE if key=="barcode" else EXTERNAL),
                     (183,("CLIENTE" if key=="reference" else "OUTRO").ljust(20)),
                     (203,(" BANCO" if key=="our_number" else "OUTRO").ljust(20)),lot=2), j52(lot=2),
                   z((15,(" RECIBO" if key=="code" else "OUTRO").ljust(64)),
                     (79,(" PROTOCOLO" if key=="protocol" else "OUTRO").ljust(25)),lot=2),
                   form="30" if key=="barcode" else "31",lot=2)
    result = pagfor.parse_santander_boleto_return(content(first,second),production=True)
    assert not any(group.payments[0].is_settled for group in result.batches)


@pytest.mark.parametrize("data", [
    content(), content(batch()), content(batch(j())), content(batch(j(), z(seq=2))),
    content(batch(j(), j52(seq=3))), content(batch(j(),j52(),j52(seq=3))),
    content(batch(j(),j52(),detail("J 0053",3,1))), content(batch(j(),j52(),z(),b(seq=4))),
    content(batch(j(),j52(),form="47")), content(batch(j(),j52(),version="031")),
    content(batch(j(),j52()),head=((143,"1"),)), content(batch(j(),j52()),tail=((24,"000002"),)),
])
def test_rejects_unsupported_structure(data):
    with pytest.raises(ValueError):
        pagfor.parse_santander_boleto_return(data)
