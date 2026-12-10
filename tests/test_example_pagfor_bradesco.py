import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("output_name", [None, "minha_remessa_bradesco.rem"])
def test_pagfor_bradesco_example_writes_cnab_240(tmp_path, output_name):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_bradesco.py"
    arguments = [] if output_name is None else [output_name]
    result = subprocess.run(
        [sys.executable, str(script), *arguments],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    content = (tmp_path / (output_name or "pagamentos_bradesco.rem")).read_bytes()
    assert content.isascii()
    *records, terminator = content.split(b"\r\n")
    assert terminator == b""
    assert [len(record) for record in records] == [240] * 6
    assert all(b"\r" not in record and b"\n" not in record for record in records)
    assert [record[:3] for record in records] == [b"237"] * 6
    assert [record[7:8] for record in records] == [b"0", b"1", b"3", b"3", b"5", b"9"]
    assert [record[13:14] for record in records[2:4]] == [b"A", b"B"]
