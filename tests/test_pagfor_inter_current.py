from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, ConcessionPayment, IdentifiedParty, InterPagForGenerator, PostalAddress, parse_inter_return
from test_pagfor_inter import BOLETO, PIX, pix_remittance


DAY = date(2026, 12, 15)
ACCOUNT = AccountPayment(
    Beneficiary("Favorecido", "01234567890", BankAccount("341", "1234", "5", "987654", "7", account_type="01")),
    DAY, Decimal("19.95"), "NF-100", "000", transfer_method="TED", transfer_code="00005", ispb="60701190",
)
BOLETO = replace(BOLETO, payer_reference="12345", our_number="67890")
CONCESSION = ConcessionPayment("82640000000112500000000000000000000000000001", "Agua", DAY, DAY,
                               Decimal("11.25"), "GUIA-1", "42")


def current(*payments):
    documents = ("9988",) * len(payments) if payments and type(payments[0]) is type(BOLETO) else None
    return InterPagForGenerator().generate(pix_remittance(*payments), layout="current_107", boleto_documents=documents)


def test_current_ted_account_uses_inter_107_and_046_fields():
    result = current(ACCOUNT)
    assert not result.errors
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[163:166] == "107" and batch[7:16] == "1C2003046"
    assert a[13:43] == "A0000003410123450000009876547 "
    assert a[177:224] == " " * 22 + "01" + " " * 18 + "00005"
    assert b[13:32] == "B   1" + "00001234567890"
    assert b[127:232] == " " * 105 and b[232:240] == "60701190"
    assert subtotal[17:41] == "000004" + "000000000000001995"


def test_current_ted_optional_address_uses_specific_widths_and_multilot():
    address = PostalAddress("Rua das Flores", "12A", "Porto Alegre", "90010020", "RS", "Sala 4", "Centro")
    result = InterPagForGenerator().generate_batches(
        (pix_remittance(ACCOUNT), pix_remittance(CONCESSION)), layout="current_107",
        beneficiary_addresses=((address,), None),
    )
    assert not result.errors
    b = result.content.decode("ascii").splitlines()[3]
    assert b[32:127] == ("RUA DAS FLORES".ljust(35) + "12A".ljust(5) + "SALA 4".ljust(15)
                         + "CENTRO".ljust(15) + "PORTO ALEGRE".ljust(15) + "90010020RS")


def test_current_company_address_is_recorded_per_batch_including_pix():
    address = PostalAddress("Av Paulista", "1000", "Sao Paulo", "01311000", "SP", "Sala 2")
    generator = InterPagForGenerator()
    result = generator.generate_batches((pix_remittance(ACCOUNT), pix_remittance(PIX)), layout="current_107",
                                        company_addresses=(address, address))
    assert not result.errors
    batches = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    expected = "AV PAULISTA".ljust(30) + "01000" + "SALA 2".ljust(15) + "SAO PAULO".ljust(20) + "01311000SP"
    assert all(row[142:222] == expected for row in batches)
    assert generator.generate(pix_remittance(PIX), company_address=address).errors[0].field == "company_address"
    invalid = replace(address, neighborhood="Centro")
    assert generator.generate(pix_remittance(PIX), layout="current_107", company_address=invalid).errors[0].field == "company_address.neighborhood"
    invalid = replace(address, number="SN")
    assert generator.generate(pix_remittance(ACCOUNT), layout="current_107", company_address=invalid).errors[0].field == "company_address.number"


def test_current_boleto_uses_inter_j_and_j52_fields():
    result = current(BOLETO)
    assert not result.errors
    _, batch, j, j52, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2031046"
    assert j[182:202] == "12345".zfill(20) and j[202:222] == "67890".zfill(20)
    assert j[222:230] == " " * 8
    assert j52[13:19] == "J 0052" and j52[19] == "2"
    assert j52[131:187] == " " * 56 and j52[187:240] == "9988".zfill(53)
    assert subtotal[17:41] == "000004" + "000000000000001980"


def test_current_concession_preserves_own_numeric_number():
    result = current(CONCESSION)
    assert not result.errors
    _, batch, o, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2011046" and o[13:17] == "O000"
    assert o[122:142] == "GUIA-1".ljust(20) and o[142:162] == "42".zfill(20)
    assert subtotal[17:41] == "000003" + "000000000000001125"


@pytest.mark.parametrize("key", ("pix.example.com/cob/123", "pix@example.com"))
def test_current_pix_boleto_has_both_j52_records(key):
    result = current(replace(BOLETO, pix_key=key, pix_txid="TX42"))
    assert not result.errors
    _, batch, j, conventional, pix, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2047046" and j[13:14] == "J"
    assert conventional[13:19] == pix[13:19] == "J 0052"
    assert conventional[131:187] == " " * 56 and conventional[187:240] == "9988".zfill(53)
    assert pix[131:210] == key.ljust(79) and pix[210:240] == "TX42".ljust(30)
    assert subtotal[17:41] == "000005" + "000000000000001980"


def test_current_multilot_combines_standard_and_pix_and_legacy_stays_default():
    generator = InterPagForGenerator()
    files = (pix_remittance(ACCOUNT), pix_remittance(BOLETO), pix_remittance(CONCESSION), pix_remittance(PIX))
    result = generator.generate_batches(files, layout="current_107", boleto_documents=(None, ("9988",), None, None))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[11:16] for row in rows if row[7] == "1"] == ["03046", "31046", "11046", "45046"]
    assert rows[-1][17:29] == "000004000017"
    # Simulação estrutural de retorno: a data e demais dados continuam fictícios.
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    parsed = parse_inter_return(("\r\n".join(rows) + "\r\n").encode("ascii"), production=True)
    assert parsed.batch_types == ("account", "boleto", "concession", "account")
    assert all(not payment.is_settled for batch in parsed.batches for payment in batch.payments)
    legacy = generator.generate(pix_remittance(CONCESSION))
    assert not legacy.errors and legacy.content.decode("ascii").splitlines()[0][163:166] == "103"


@pytest.mark.parametrize(("payment", "field"), [
    (replace(ACCOUNT, clearing_house_code="018"), "clearing_house_code"),
    (replace(ACCOUNT, transfer_code="12345"), "transfer_code"),
    (replace(BOLETO, payer_reference="NF-123"), "payer_reference"),
    (replace(BOLETO, payer=IdentifiedParty("Outra", "11222333000181")), "payer"),
    (replace(BOLETO, dda_linked=True), "dda_linked"),
])
def test_current_rejects_unrepresentable_input(payment, field):
    result = current(payment)
    assert result.content is None and result.errors[0].field == field


def test_current_rejects_legacy_tax_profile_and_unknown_layout():
    generator = InterPagForGenerator()
    assert generator.generate(pix_remittance(ACCOUNT), layout="invalid").errors[0].field == "layout"
    assert generator.generate(pix_remittance(ACCOUNT), layout="current_107", tax_profile="acbr_compatibility").errors[0].field == "layout"
    assert generator.generate(pix_remittance(BOLETO), layout="current_107").errors[0].field == "boleto_documents"
    assert generator.generate(pix_remittance(BOLETO), layout="current_107", boleto_documents=("AB",)).errors[0].field == "boleto_documents"
    address = PostalAddress("Rua", "1", "Cidade", "12345678", "SP")
    assert generator.generate(pix_remittance(ACCOUNT), beneficiary_addresses=(address,)).errors[0].field == "beneficiary_addresses"
    assert generator.generate(pix_remittance(PIX), layout="current_107", beneficiary_addresses=(address,)).errors[0].field == "beneficiary_addresses"
    assert generator.generate(pix_remittance(ACCOUNT), layout="current_107", beneficiary_addresses=()).errors[0].field == "beneficiary_addresses"
    long_city = replace(address, city="X" * 16)
    assert generator.generate(pix_remittance(ACCOUNT), layout="current_107", beneficiary_addresses=(long_city,)).errors[0].field == "address.city"
