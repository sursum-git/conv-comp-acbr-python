import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,segment", [
    ([], "pagamentos_sicoob.rem", b"A"), (["exemplo.rem"], "exemplo.rem", b"A"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"J"),
    (["--concessionaria", "contas.rem"], "contas.rem", b"O"),
])
def test_sicoob_example_writes_remittance(tmp_path, args, filename, segment):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicoob.py"), *args],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (5 if segment == b"O" else 6)
    assert records[0][163:166] == b"087"
    assert records[2][8:14] == b"00001" + segment
    if segment == b"O":
        assert records[1][:17] == b"75600011C2211012 "
    elif segment == b"J":
        assert records[1][:17] == b"75600011C2031040 "
        assert records[3][8:19] == b"00002J 0052"
    else:
        assert records[1][:17] == b"75600011C2001045 "
        assert records[3][8:14] == b"00002B"


def test_sicoob_example_writes_fgts_o_w1_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicoob.py"), "--fgts", "fgts.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / "fgts.rem").read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * 6
    assert records[0][163:166] == b"087"
    assert records[1][:17] == b"75600011C2211012 "
    assert bytes(record[13] for record in records[2:-2]) == b"OW"
    assert records[2][8:13] == b"00001" and records[3][8:13] == b"00002"
    assert records[3][14:16] == b"19"


def test_sicoob_example_writes_payroll_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicoob.py"), "--folha", "folha.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / "folha.rem").read_bytes().split(b"\r\n")
    assert end == b"" and [len(line) for line in records] == [240] * 6
    assert records[1][:17] == b"75600011C3001045 "
    assert records[1][102:142] == b"FOLHA EXEMPLO".ljust(40)
    assert bytes(record[13] for record in records[2:-2]) == b"AB"


@pytest.mark.parametrize(("mode", "filename", "batch_header", "beneficiary_registration"), [
    ("--poupanca", "poupanca_sicoob.rem", b"75600011C2005045 ", b"100001234567890"),
    ("--ted-mesma-titularidade", "ted_propria_sicoob.rem", b"75600011C2043045 ", b"212345678000195"),
])
def test_sicoob_example_writes_savings_and_same_holder_ted(
    tmp_path, mode, filename, batch_header, beneficiary_registration,
):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicoob.py"), mode, filename],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b"" and [len(line) for line in records] == [240] * 6
    assert records[1][:17] == batch_header
    assert bytes(record[13] for record in records[2:-2]) == b"AB"
    assert records[3][17:32] == beneficiary_registration
