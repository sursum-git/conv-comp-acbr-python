from dataclasses import replace
from datetime import date

from pagfor import BanrisulPagForGenerator, parse_banrisul_account_return
from pagfor import BanrisulTransferReschedule
from test_pagfor_banrisul import remittance
from test_pagfor_banrisul_account_return import a, batch, content


def reschedule(remittance):
    return BanrisulPagForGenerator().generate_transfer_rescheduling(
        remittance, original_agreement_code="0042", last_file_sequence=77,
    )


def test_alteracao_data_credito_preserva_dados_e_valor(remittance):
    payment, = remittance.payments
    initial = BanrisulPagForGenerator().generate(remittance).content.decode("ascii").splitlines()
    entry = BanrisulTransferReschedule(payment, date(2026, 12, 20))
    result = reschedule(replace(remittance, payments=(entry,)))
    assert not result.errors
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    expected = initial[2]
    assert a[:14] == expected[:14] and a[14:17] == "519"
    assert a[17:93] == expected[17:93] and a[93:101] == "20122026"
    assert a[101:] == expected[101:] and b == initial[3]
    assert header == initial[0] and batch == initial[1]
    assert subtotal[17:41] == "000004000000000000001995" and trailer[17:29] == "000001000006"


def test_alteracao_credito_preserva_cnpj_alfanumerico(remittance):
    payment = replace(remittance.payments[0], beneficiary=replace(remittance.payments[0].beneficiary, tax_id="23DEF45602FG42"))
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    entry = BanrisulTransferReschedule(payment, date(2026, 12, 20))
    result = reschedule(replace(remittance, company=company, payments=(entry,)))
    assert not result.errors
    header, batch, detail, complement, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "212ABC34501DE35"
    assert detail[14:17] == "519" and complement[17:32] == "223DEF45602FG42"


def test_alteracao_recusa_ted_data_passada_e_referencia_repetida(remittance):
    original, = remittance.payments
    current = BanrisulTransferReschedule(original, date(2026, 12, 20))
    invalid_cases = [
        (replace(current, original_payment=replace(original, transfer_method="TED")), "transfer_method"),
        (replace(current, new_payment_date=date(2026, 12, 9)), "new_payment_date"),
        (replace(current, original_payment=replace(original, reference="000")), "reference"),
    ]
    for entry, field in invalid_cases:
        result = reschedule(replace(remittance, payments=(entry,)))
        assert result.content is None and result.errors[0].field == field
    duplicate = reschedule(replace(remittance, payments=(current, current)))
    assert duplicate.content is None and duplicate.errors[0].field == "reference"
    wrong_agreement = BanrisulPagForGenerator().generate_transfer_rescheduling(
        replace(remittance, payments=(current,)), original_agreement_code="0043", last_file_sequence=77,
    )
    assert wrong_agreement.errors[0].field == "original_agreement_code"


def test_arquivo_multilote_admite_alteracao_e_rejeita_referencia_repetida(remittance):
    payment, = remittance.payments
    entry = BanrisulTransferReschedule(payment, date(2026, 12, 20))
    update = replace(remittance, payments=(entry,))
    generator = BanrisulPagForGenerator()
    inclusion = replace(remittance, payments=(replace(payment, reference="OUTRA"),))
    result = generator.generate_batches((inclusion, update), operations=("include", "reschedule_transfer"),
                                        original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert [(row[3:7], row[14:17]) for row in lines if row[7] == "3" and row[13] == "A"] == [
        ("0001", "000"), ("0002", "519")]
    duplicate = generator.generate_batches((update, update), operations=("reschedule_transfer",) * 2,
                                           original_agreement_code="0042", last_file_sequence=77)
    assert duplicate.content is None and duplicate.errors[0].field == "reference"
    for lots, actions in (((remittance, update), ("include", "reschedule_transfer")),
                          ((update, remittance), ("reschedule_transfer", "include"))):
        collision = generator.generate_batches(lots, operations=actions,
                                               original_agreement_code="0042", last_file_sequence=77)
        assert collision.content is None and collision.errors[0].field == "reference"


def test_retorno_de_alteracao_permanece_para_conferencia():
    parsed = parse_banrisul_account_return(content(batch(a(p15="519"))), production=True, payment_file=True)
    payment, = parsed.batches[0].payments
    assert payment.movement == "5" and payment.instruction == "19" and not payment.is_settled
