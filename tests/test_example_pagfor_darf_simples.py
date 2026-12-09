import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("arguments", "filename"),
    [
        ([], "pagfor_darf_simples_bb.cnab"),
        (["remessa-darf-simples.cnab"], "remessa-darf-simples.cnab"),
    ],
)
def test_pagfor_darf_simples_example_writes_cnab_240(tmp_path, arguments, filename):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_darf_simples_banco_do_brasil.py"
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
    assert [len(record) for record in records] == [240] * 5
    assert all(b"\r" not in record and b"\n" not in record for record in records)
    assert [record[7:8] for record in records] == [b"0", b"1", b"3", b"5", b"9"]
    assert records[1][9:13] == b"9818"
    assert records[2][13:14] == b"N"
    assert records[2][110:116] == b"006106"
    assert records[2][132:134] == b"18"
