import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,form,segments", [
    ([], "pagamentos_banrisul.rem", b"01", (b"A", b"B")),
    (["exemplo.rem"], "exemplo.rem", b"01", (b"A", b"B")),
    (["--boleto", "boleto.rem"], "boleto.rem", b"31", (b"J", b"J")),
])
def test_banrisul_example_writes_remittance(tmp_path, args, filename, form, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"), *args], cwd=tmp_path,
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * 6
    assert records[0][163:166] == b"107"
    assert records[1][:17] == b"04100011C20" + form + b"107 "
    assert records[2][8:14] == b"00001" + segments[0]
    assert records[3][8:14] == b"00002" + segments[1]
