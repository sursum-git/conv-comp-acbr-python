from dataclasses import replace
from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_caixa import judicial_deposit, remittance


def generator():
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T"))


def cancel(remittance, *, agreement="001234010098", last_sequence=6):
    return generator().generate_judicial_deposit_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def test_judicial_cancellation_preserves_original_and_zeros_total(remittance, judicial_deposit):
    lot = replace(remittance, payments=(judicial_deposit,))
    inclusion = generator().generate(lot)
    excluded = cancel(lot)
    assert not inclusion.errors and not excluded.errors
    original_rows = inclusion.content.decode("ascii").splitlines()
    rows = excluded.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C2071041"
    assert rows[2][:14] == original_rows[2][:14]
    assert rows[2][14:17] == "900"
    assert rows[2][17:] == original_rows[2][17:]
    assert rows[3] == original_rows[3]
    assert rows[2][197:215] == judicial_deposit.judicial_identifier
    assert rows[4][17:41] == "000004" + "0" * 18
    assert rows[-1][17:29] == "000001000006"


def test_judicial_cancellation_rejects_wrong_context_and_duplicate(remittance, judicial_deposit):
    lot = replace(remittance, payments=(judicial_deposit,))
    for result, field in (
        (cancel(lot, agreement="001234010099"), "original_agreement_code"),
        (cancel(lot, last_sequence=5), "sequence"),
        (cancel(replace(lot, payments=(judicial_deposit, judicial_deposit))), "reference"),
        (cancel(replace(lot, payments=remittance.payments)), "payments"),
    ):
        assert result.content is None and result.errors[0].field == field


def test_judicial_cancellation_works_with_other_lots_and_detects_duplicates(remittance, judicial_deposit):
    judicial = replace(remittance, payments=(replace(judicial_deposit, reference="29"),))
    result = generator().generate_cancellation_batches(
        (remittance, judicial), operations=("account", "judicial_deposit"),
        original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[5][7:16] == "1C2071041"
    assert rows[6][14:17] == "900"
    assert rows[7][13] == "B"
    assert rows[-1][17:29] == "000002000010"

    same_identity = replace(judicial, payments=(replace(judicial_deposit, reference="28"),))
    result = generator().generate_cancellation_batches(
        (remittance, same_identity), operations=("account", "judicial_deposit"),
        original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None and result.errors[0].field == "reference"
