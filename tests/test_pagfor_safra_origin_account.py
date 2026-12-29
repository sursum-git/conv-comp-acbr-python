from dataclasses import replace
from datetime import date
from decimal import Decimal

from pagfor import DarjPayment, SafraPagForGenerator
from test_pagfor_safra import boleto, payment, remittance


def test_supplier_origin_rejects_unrepresented_payment_account_in_all_paths():
    generator = SafraPagForGenerator()
    base = remittance(payment())
    account = replace(base.company.bank_account, payment_account_number="123456789")
    invalid = replace(base, company=replace(base.company, bank_account=account))
    qr = boleto(barcode="", due_date=None, title_amount=Decimal(0), discount=Decimal(0), addition=Decimal(0),
                pix_key="pix@example.com")
    darj = DarjPayment(
        "59", "01234567890", "Nome", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "1", "",
    )
    results = (
        generator.generate(invalid),
        generator.generate(replace(invalid, payments=(boleto(),))),
        generator.generate(replace(invalid, payments=(qr,))),
        generator.generate(replace(invalid, payments=(darj,)), darj_profile="acbr_compatibility"),
        generator.generate_batches((invalid, invalid)),
    )
    for result in results:
        assert result.content is None
        assert result.errors[0].field == "payment_account_number"


def test_supplier_origin_keeps_safra_specific_type_as_header_part():
    result = SafraPagForGenerator().generate(remittance(payment()))
    assert not result.errors
    header, batch = result.content.decode("ascii").splitlines()[:2]
    assert header[58:70] == batch[58:70] == "000027000045"
