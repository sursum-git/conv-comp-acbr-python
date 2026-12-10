import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("output_name", [None, "minha_remessa_licenciamento.rem"])
def test_pagfor_licensing_example_writes_cnab_240(tmp_path, output_name):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "pagfor_bb_licenciamento.py"
    arguments = [] if output_name is None else [output_name]
    result = subprocess.run(
        [sys.executable, str(script), *arguments],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    content = (tmp_path / (output_name or "pagfor_bb_licenciamento.rem")).read_bytes()
    assert content.isascii()
    *records, terminator = content.split(b"\r\n")
    assert terminator == b""
    assert [len(record) for record in records] == [240] * 5
    assert all(b"\r" not in record and b"\n" not in record for record in records)
    assert [record[7:8] for record in records] == [b"0", b"1", b"3", b"5", b"9"]
    assert records[1][9:13] == b"9826"
    assert records[2][13:14] == b"N"
    assert records[2][132:134] == b"26"
    assert records[2][161:175] == b"51001234567890"
