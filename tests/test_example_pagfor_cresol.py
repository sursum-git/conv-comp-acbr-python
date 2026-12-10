import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,batch,segments", [
    ([], "pagamentos_cresol.rem", b"01045", b"AB"),
    (["exemplo.rem"], "exemplo.rem", b"01045", b"AB"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"31040", b"JJ"),
])
def test_cresol_example_writes_remittance(tmp_path, args, filename, batch, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_cresol.py"), *args],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * 6
    assert records[0][163:166] == b"087"
    assert records[1][:17] == b"13300011C20" + batch + b" "
    assert records[2][8:14] == b"00001" + segments[:1]
    assert records[3][8:14] == b"00002" + segments[1:]
