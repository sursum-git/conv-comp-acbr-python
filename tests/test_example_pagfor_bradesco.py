import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("arguments,filename,segments,form", [
    ([], "pagamentos_bradesco.rem", b"AB", b"01"),
    (["minha_remessa_bradesco.rem"], "minha_remessa_bradesco.rem", b"AB", b"01"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"JJ", b"30"),
    (["--pix", "pix.rem"], "pix.rem", b"JJ", b"47"),
])
def test_pagfor_bradesco_example_writes_cnab_240(tmp_path, arguments, filename, segments, form):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_bradesco.py"
    result = subprocess.run(
        [sys.executable, str(script), *arguments],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    content = (tmp_path / filename).read_bytes()
    assert content.isascii()
    *records, terminator = content.split(b"\r\n")
    assert terminator == b""
    assert [len(record) for record in records] == [240] * 6
    assert all(b"\r" not in record and b"\n" not in record for record in records)
    assert [record[:3] for record in records] == [b"237"] * 6
    assert [record[7:8] for record in records] == [b"0", b"1", b"3", b"3", b"5", b"9"]
    assert b"".join(record[13:14] for record in records[2:4]) == segments
    assert records[1][11:13] == form
