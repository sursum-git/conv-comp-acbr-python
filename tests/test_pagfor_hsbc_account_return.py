"""Leitura ACBr estrutural e preservação do arquivo HSBC 020."""

import pytest

from pagfor.hsbc_account_return import HsbcAccountReturn, parse_hsbc_account_return
from test_pagfor_acbr_account_return import a, b, batch, content, z
from test_pagfor_hsbc import ACCOUNT, generate, remittance


def test_ler_acbr_preserva_complementos_e_nao_da_baixa():
    data = content(
        batch(a(bank="269"), b(bank="269"), z(bank="269", sequence=3),
              bank="269", form="03", version="020"),
        bank="269", version="020", terminal_ctrl_z=True,
    )
    result = parse_hsbc_account_return(data, layout="acbr_compatibility")
    assert isinstance(result, HsbcAccountReturn)
    assert result.acbr.bank_code == "269" and result.acbr.file_version == "020"
    payment, = result.acbr.batches[0].payments
    assert payment.payer_reference == "REF-0001" and not payment.is_settled
    assert [complement.kind for complement in payment.complements] == ["B", "Z"]
    assert result.raw_records == tuple(data[:-1].splitlines())


def test_registros_reais_da_remessa_sao_preservados_sem_inferir_valor_retorno():
    generated = generate(remittance(ACCOUNT))
    assert not generated.errors
    rows = generated.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    result = parse_hsbc_account_return(b"\r\n".join(rows) + b"\r\n", layout="acbr_compatibility")
    payment, = result.acbr.batches[0].payments
    assert payment.scheduled_amount is None and not payment.is_settled
    assert result.raw_records == tuple(rows)
    assert result.raw_records[2][121:134] == b"0000000001019"


def test_layout_envelope_e_ctrl_z_interno_sao_validados():
    data = content(batch(a(bank="269"), bank="269", version="020"), bank="269", version="020")
    with pytest.raises(ValueError, match="layout"):
        parse_hsbc_account_return(data, layout="unknown")
    with pytest.raises(ValueError):
        parse_hsbc_account_return(data.replace(b"26900000", b"00100000", 1), layout="acbr_compatibility")
    with pytest.raises(ValueError, match="Ctrl-Z"):
        parse_hsbc_account_return(data[:200] + b"\x1a" + data[201:], layout="acbr_compatibility")
