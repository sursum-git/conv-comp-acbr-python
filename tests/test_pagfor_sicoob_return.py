import pagfor
import pytest

from test_pagfor_sicoob_account_return import a, b, batch as account_batch, contents, pix_b, z
from test_pagfor_sicoob_boleto_return import batch as boleto_batch, j, j52
from test_pagfor_sicoob_concession_return import batch as concession_batch, o
from test_pagfor_sicoob_tax_return import batch as tax_batch, n


def receipt(code, protocol, *, lot, seq):
    return z((15, code * 64), (79, protocol * 25), lot=lot, seq=seq)


def mixed_lots():
    return (
        account_batch(a(lot=1), b(lot=1), receipt("A", "P", lot=1, seq=3), lot=1),
        account_batch(a((74, "DOC-FOLHA".ljust(20)), (135, "FOLHA-0002"), lot=2), b(lot=2), receipt("B", "Q", lot=2, seq=3),
                      lot=2, service="30", header=((103, "FOLHA DEZEMBRO".ljust(40)),)),
        boleto_batch(j(lot=3), j52(lot=3), receipt("C", "R", lot=3, seq=3), lot=3),
        concession_batch(o(lot=4), receipt("D", "S", lot=4, seq=2), lot=4),
        tax_batch(n(lot=5), receipt("E", "T", lot=5, seq=2), lot=5),
    )


def test_financial_lots_and_payroll_are_read_in_order():
    result = pagfor.parse_sicoob_return(contents(*mixed_lots()), production=True)
    assert isinstance(result, pagfor.SicoobReturn)
    assert result.batch_types == ("account", "payroll", "boleto", "concession", "tax")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True, True, True, True]
    assert not any(batch.payments[0].is_settled for batch in pagfor.parse_sicoob_return(contents(*mixed_lots())).batches)


@pytest.mark.parametrize("field", ["code", "protocol"])
def test_shared_receipt_identifiers_across_families_prevent_settlement(field):
    account, _, _, _, _ = mixed_lots()
    code, protocol = ("A", "R") if field == "code" else ("C", "P")
    boleto = boleto_batch(j(lot=2), j52(lot=2), receipt(code, protocol, lot=2, seq=3), lot=2)
    result = pagfor.parse_sicoob_return(contents(account, boleto), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


@pytest.mark.parametrize("family", ["boleto", "concession", "tax"])
def test_shared_company_reference_across_families_requires_review(family):
    reference = "REF-COMUM".ljust(20)
    account = account_batch(a((74, reference)), b(), receipt("A", "P", lot=1, seq=3))
    if family == "boleto":
        other = boleto_batch(j((183, reference), lot=2), j52(lot=2), receipt("B", "Q", lot=2, seq=3), lot=2)
    elif family == "concession":
        other = concession_batch(o((123, reference), lot=2), receipt("B", "Q", lot=2, seq=2), lot=2)
    else:
        other = tax_batch(n((18, reference), lot=2), receipt("B", "Q", lot=2, seq=2), lot=2)
    result = pagfor.parse_sicoob_return(contents(account, other), production=True)
    assert result.batch_types == ("account", family)
    assert [batch.payments[0].payer_reference for batch in result.batches] == [reference.rstrip(), reference.rstrip()]
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_company_reference_does_not_collide_with_bank_reference():
    reference = "COMUM-01".ljust(20)
    account = account_batch(a((74, reference)), b(), receipt("A", "P", lot=1, seq=3))
    boleto = boleto_batch(j((203, reference), lot=2), j52(lot=2), receipt("B", "Q", lot=2, seq=3), lot=2)
    result = pagfor.parse_sicoob_return(contents(account, boleto), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True]


def test_company_reference_across_supplier_and_payroll_requires_review():
    reference = "REF-COMUM".ljust(20)
    supplier = account_batch(a((74, reference)), b(), receipt("A", "P", lot=1, seq=3))
    payroll = account_batch(a((74, reference), (135, "OUTRO-NUMERO".ljust(20)), lot=2), b(lot=2),
                            receipt("B", "Q", lot=2, seq=3), lot=2, service="30",
                            header=((103, "FOLHA DEZEMBRO".ljust(40)),))
    result = pagfor.parse_sicoob_return(contents(supplier, payroll), production=True)
    assert result.batch_types == ("account", "payroll")
    assert [batch.payments[0].payer_reference for batch in result.batches] == [reference.rstrip(), reference.rstrip()]
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_duplicate_company_reference_same_family_requires_review():
    reference = "REF-COMUM".ljust(20)
    first = account_batch(a((74, reference)), b(), receipt("A", "P", lot=1, seq=3))
    second = account_batch(a((74, reference), (135, "OUTRO-NUMERO".ljust(20)), lot=2), b(lot=2),
                           receipt("B", "Q", lot=2, seq=3), lot=2)
    result = pagfor.parse_sicoob_return(contents(first, second), production=True)
    assert result.batch_types == ("account", "account")
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_duplicate_transfer_identity_across_payroll_and_supplier_lots_is_reconciled():
    account = account_batch(a(), b(), lot=1)
    payroll = account_batch(a(lot=2), b(lot=2), lot=2, service="30",
                            header=((103, "FOLHA DEZEMBRO".ljust(40)),))
    result = pagfor.parse_sicoob_return(contents(account, payroll), production=True)
    assert result.batch_types == ("account", "payroll")
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


@pytest.mark.parametrize("family", ["boleto", "concession", "tax"])
def test_duplicate_business_identity_across_lots_prevents_settlement(family):
    if family == "boleto":
        make = lambda number, code: boleto_batch(j(lot=number), j52(lot=number),
                                                 receipt(code, code, lot=number, seq=3), lot=number)
    elif family == "concession":
        make = lambda number, code: concession_batch(o(lot=number), receipt(code, code, lot=number, seq=2), lot=number)
    else:
        make = lambda number, code: tax_batch(n(lot=number), receipt(code, code, lot=number, seq=2), lot=number)
    result = pagfor.parse_sicoob_return(contents(make(1, "A"), make(2, "B")), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_pix_remains_for_manual_review_in_each_family():
    pix = account_batch(a((18, "009756")), pix_b(), form="45")
    qr = boleto_batch(j(lot=2), j52((132, "https://pix.example/01"), (211, "TXID-SICOOB-01"), lot=2),
                      receipt("C", "R", lot=2, seq=3), lot=2, form="47")
    result = pagfor.parse_sicoob_return(contents(pix, qr), production=True)
    assert result.batches[0].payments[0].pix is not None
    assert result.batches[1].payments[0].pix_j52 is not None
    assert not any(batch.payments[0].is_settled for batch in result.batches)


def test_latin1_company_is_accepted_for_boleto_but_not_other_families():
    name = "EMPRESA SÃO JOSÉ"
    name_field = (73, name.ljust(30))
    account = account_batch(a(), b(), lot=1, header=(name_field,))
    boleto = boleto_batch(j(lot=2), j52((36, name.ljust(40)), lot=2),
                          receipt("C", "R", lot=2, seq=3), lot=2, header=(name_field,))
    result = pagfor.parse_sicoob_return(contents(account, boleto, header=(name_field,)), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, True]


def test_invalid_later_batch_rejects_complete_file():
    account = account_batch(a(), b())
    invalid = boleto_batch(j(lot=2), j52(lot=2), lot=2, form="99")
    with pytest.raises(ValueError, match="não suportado"):
        pagfor.parse_sicoob_return(contents(account, invalid), production=True)
