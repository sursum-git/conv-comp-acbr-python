"""Retorno HSBC misto, a partir de registros sintéticos do gerador existente."""

import pytest

import pagfor
from pagfor import parse_hsbc_return
from test_pagfor_hsbc import ACCOUNT, BOLETO, DARJ, UTILITY, remittance


def _mixed_return():
    payments = (BOLETO, ACCOUNT, UTILITY, DARJ)
    result = pagfor.HsbcPagForGenerator().generate_batches(
        tuple(remittance(payment) for payment in payments),
        batch_options=({}, {}, {}, {"darj_profile": "acbr_compatibility"}),
    )
    assert not result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return rows


def _content(rows):
    return b"\r\n".join(rows) + b"\r\n"


def test_retorno_misto_preserva_ordem_registros_e_nao_da_baixa():
    rows = _mixed_return()
    result = parse_hsbc_return(_content(rows) + b"\x1a", layout="acbr_compatibility")

    assert result.batch_types == ("boleto", "account", "concession", "tax")
    assert (result.file_version, result.file_sequence) == ("020", 57)
    assert result.raw_records == tuple(rows)
    assert result.raw_header.encode("ascii") == rows[0]
    assert result.raw_trailer.encode("ascii") == rows[-1]
    header = pagfor.extract_return_file_header(result.raw_header)
    assert header.bank_code == "269" and header.file_sequence == "000057"
    assert int(rows[-1][17:23]) == 4
    assert int(rows[-1][23:29]) == len(rows)
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    account, = result.batches[1].payments
    assert account.scheduled_amount is None
    account_record = next(row for row in rows if row[13:14] == b"A")
    assert account_record[121:134] == b"0000000001019"
    assert any(row[13:14] == b"O" and row[161:162] == b"N" for row in result.raw_records)
    assert any(row[13:14] == b"N" for row in result.raw_records)


def test_total_fisico_incorreto_e_rejeitado():
    rows = _mixed_return()
    rows[-1] = rows[-1][:23] + b"000001" + rows[-1][29:]
    with pytest.raises(ValueError):
        parse_hsbc_return(_content(rows), layout="acbr_compatibility")


def test_perfil_invalido_e_ctrl_z_interno_sao_rejeitados():
    data = _content(_mixed_return())
    with pytest.raises(ValueError, match="layout"):
        parse_hsbc_return(data, layout="unknown")
    with pytest.raises(ValueError, match="Ctrl-Z"):
        parse_hsbc_return(data[:200] + b"\x1a" + data[201:], layout="acbr_compatibility")
