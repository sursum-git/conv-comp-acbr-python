from dataclasses import replace

import pytest

from pagfor import PagForGenerator, parse_bb_tax_return
from pagfor import banco_do_brasil
from pagfor.models import BBComplementaryInformation, BBPaymentWithComplementaryInformation
from pagfor_bb_return_fixtures import contents, record, w, z
from test_pagfor_banco_do_brasil import concession, darf, remittance
from test_pagfor_bb_boleto_tax_return import lot, tax


@pytest.mark.parametrize("fixture", ["concession", "darf"])
def test_w_complement_sequences_and_amounts(remittance, request, fixture):
    payment = request.getfixturevalue(fixture)
    entries = (BBComplementaryInformation("1", "Referência do cliente", "Linha 2"),
               BBComplementaryInformation("2", "Impressão"))
    wrapped = BBPaymentWithComplementaryInformation(payment, entries)
    generator = PagForGenerator()
    result = generator.generate(replace(remittance, payments=(wrapped, payment)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001" + ("O" if fixture == "concession" else "N"),
                                                   "00002W", "00003W", "00004" + ("O" if fixture == "concession" else "N")]
    assert rows[3][14:16] == "11" and rows[4][14:16] == "22"
    assert rows[3][16:96] == "REFERENCIA DO CLIENTE".ljust(80)
    assert rows[3][96:176] == "LINHA 2".ljust(80)
    assert rows[3][176:230] == " " * 54 and rows[3][230:] == "0" * 10
    assert int(rows[-2][17:23]) == 6
    baseline = generator.generate(replace(remittance, payments=(payment, payment)))
    assert rows[-2][23:41] == baseline.content.decode("ascii").splitlines()[-2][23:41]


def test_w_is_preserved_on_exclusion(remittance, concession):
    wrapped = BBPaymentWithComplementaryInformation(concession, (BBComplementaryInformation("1", "Minha referência"),))
    generator = PagForGenerator()
    normal = generator.generate(replace(remittance, payments=(wrapped,)))
    cancelled = generator.generate(replace(remittance, payments=(wrapped,)), cancel_concessions=True)
    assert not cancelled.errors
    before, after = normal.content.splitlines(), cancelled.content.splitlines()
    assert after[2][14:17] == b"999" and after[3] == before[3]


@pytest.mark.parametrize("information", [None, [], (), (BBComplementaryInformation("9", "x"),),
                                          (BBComplementaryInformation("1", "x" * 81),)])
def test_invalid_w_does_not_return_partial_file(remittance, concession, information):
    wrapped = BBPaymentWithComplementaryInformation(concession, information)
    result = PagForGenerator().generate(replace(remittance, payments=(concession, wrapped)))
    assert result.content is None and result.errors


def test_w_counts_toward_record_limit(remittance, concession, monkeypatch):
    monkeypatch.setattr(banco_do_brasil, "_MAX_DETAIL_RECORDS", 2)
    wrapped = BBPaymentWithComplementaryInformation(concession, (BBComplementaryInformation("1", "x"),))
    result = PagForGenerator().generate(replace(remittance, payments=(wrapped, concession)))
    assert result.content is None and result.errors


def test_tax_return_preserves_w_without_automatic_settlement():
    first, second = w(sequence=2, text="11INFO"), w(sequence=3, text="22OUTRA")
    result = parse_bb_tax_return(contents(lot(tax(form="16"), first, second, z(sequence=4), form="16"), stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert tuple(row.encode("latin-1") for row in payment.raw_w_complements) == (first, second)
    assert not payment.is_settled and payment.authentication is not None


@pytest.mark.parametrize("blank_sequence", [False, True])
def test_tax_return_preserves_b_then_w_without_automatic_settlement(blank_sequence):
    b = record((1, "00100013" + ("     " if blank_sequence else "00002") + "B"), (18, "199999999999999"))
    b2 = record((1, "0010001300003B"), (18, "199999999999998"))
    complement = w(sequence=4, text="11INFO")
    source = contents(lot(tax(form="16"), b, b2, complement, z(sequence=5), form="16"), stage="PROCESSAMEN")
    payment = parse_bb_tax_return(source).batches[0].payments[0]
    assert payment.raw_b_complements == (b.decode("latin-1"), b2.decode("latin-1"))
    assert payment.raw_w_complements == (complement.decode("latin-1"),)
    assert not payment.is_settled and payment.authentication is not None


def test_tax_return_rejects_b_after_w():
    b = record((1, "0010001300003B"))
    source = contents(lot(tax(form="16"), w(sequence=2), b, form="16"), stage="PROCESSAMEN")
    with pytest.raises(ValueError):
        parse_bb_tax_return(source)
