import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,batch_prefix,segments,debit_indicator", [
    ([], "pagamentos_unicred_cooperativa.rem", b"13600011C2001042 ", b"AB", b"  "),
    (["exemplo.rem"], "exemplo.rem", b"13600011C2001042 ", b"AB", b"  "),
    (["--boleto", "boleto.rem"], "boleto.rem", b"13600011C2031042 ", b"JJ", b"  "),
    (["--concessionaria", "concessionaria.rem"], "concessionaria.rem", b"13600011C2211046 ", b"O", b"01"),
    (["--darj-acbr", "darj.rem"], "darj.rem", b"13600011C2221042 ", b"N", b"  "),
])
def test_unicred_cooperativa_example_writes_remittance(tmp_path, args, filename, batch_prefix, segments, debit_indicator):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_unicred_cooperativa.py"), *args],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * (len(segments) + 4)
    assert records[0][163:166] == b"103"
    assert records[1][:17] == batch_prefix
    assert records[1][222:224] == debit_indicator
    for sequence, segment in enumerate(segments, 1):
        assert records[sequence + 1][8:14] == f"{sequence:05d}".encode() + bytes((segment,))


@pytest.mark.parametrize(("service", "form"), (("22", "11"), ("20", "13")))
def test_unicred_cooperativa_example_writes_acbr_compatibility_concession(tmp_path, service, form):
    root = Path(__file__).resolve().parents[1]
    filename = f"acbr-{service}-{form}.rem"
    run = subprocess.run(
        [
            sys.executable, str(root / "examples" / "generate_pagfor_unicred_cooperativa.py"),
            "--concessionaria-acbr", "--servico-acbr", service, "--forma-acbr", form, filename,
        ],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * 5
    assert records[0][163:166] == b"103"
    assert records[1][:17] == f"13600011C{service}{form}042 ".encode()
    assert records[1][222:224] == b"  "
    assert records[2][8:14] == b"00001O"
    assert records[2][142:162] == b"nosso-1" + b" " * 13


def test_unicred_cooperativa_example_writes_pix_acbr_compatibility(tmp_path):
    root = Path(__file__).resolve().parents[1]
    filename = "pix-acbr.rem"
    run = subprocess.run(
        [
            sys.executable, str(root / "examples" / "generate_pagfor_unicred_cooperativa.py"),
            "--pix-acbr", filename,
        ],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * 6
    assert records[0][163:166] == b"103"
    assert records[1][:17] == b"13600011C2045042 "
    assert records[1][222:224] == b"  "
    assert records[2][8:14] == b"00001A"
    assert records[3][8:17] == b"00002B01 "
    assert records[3][127:226] == b"+5511987654321" + b" " * 85
