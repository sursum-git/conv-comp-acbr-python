import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,lot,segments", [
    ([], "pagamentos_santander.rem", b"01031", b"AB"), (["exemplo.rem"], "exemplo.rem", b"01031", b"AB"),
    (["--boleto", "titulos.rem"], "titulos.rem", b"31030", b"JJ"),
    (["--pix", "qr.rem"], "qr.rem", b"47031", b"JJ"),
])
def test_santander_example_writes_remittance(tmp_path, args, filename, lot, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_santander.py"), *args],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * 6
    assert records[0][163:166] == b"060"
    assert records[1][:17] == b"03300011C20" + lot + b" "
    assert records[2][8:14] == b"00001" + segments[:1]
    assert records[3][8:14] == b"00002" + segments[1:]
