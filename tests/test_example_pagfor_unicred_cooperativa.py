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
