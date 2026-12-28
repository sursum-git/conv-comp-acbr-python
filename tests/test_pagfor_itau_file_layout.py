from dataclasses import replace

import pytest

from pagfor import ItauPagForGenerator, ItauPayrollPayment, ItauScheduleInstruction
from test_pagfor_itau import remittance


@pytest.mark.parametrize("kind", ["account", "payroll", "maintenance"])
def test_current_and_legacy_layout_differ_only_in_file_header(remittance, kind):
    if kind == "payroll":
        remittance = replace(remittance, payments=(ItauPayrollPayment(remittance.payments[0]),))
    elif kind == "maintenance":
        remittance = replace(remittance, payments=(ItauScheduleInstruction("01", "BANCO-1", "cancel"),))
    generator = ItauPagForGenerator()
    legacy = generator.generate(remittance)
    explicit = generator.generate(remittance, file_layout="081")
    current = generator.generate(remittance, file_layout="080")
    assert not current.errors and not legacy.errors
    assert legacy.content == explicit.content
    assert current.content[:14] + b"081" + current.content[17:] == legacy.content


@pytest.mark.parametrize("file_layout", ["080", "081"])
def test_layout_is_shared_by_all_lots(remittance, file_layout):
    payroll = replace(remittance, payments=(ItauPayrollPayment(remittance.payments[0]),))
    generator = ItauPagForGenerator()
    result = generator.generate_batches((remittance, payroll), file_layout=file_layout)
    assert not result.errors
    assert result.content[:17] == b"34100000      " + file_layout.encode("ascii")
    assert generator.generate_batches((remittance,), file_layout=file_layout).content == generator.generate(
        remittance, file_layout=file_layout).content


@pytest.mark.parametrize("file_layout", [None, "80", "082", "", 80])
def test_unrecognized_layout_is_rejected_without_content(remittance, file_layout):
    generator = ItauPagForGenerator()
    for result in (generator.generate(remittance, file_layout=file_layout),
                   generator.generate_batches((remittance,), file_layout=file_layout)):
        assert result.content is None and result.errors[0].field == "file_layout"
