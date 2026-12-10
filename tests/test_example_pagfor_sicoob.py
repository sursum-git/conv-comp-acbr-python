import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,boleto", [
    ([], "pagamentos_sicoob.rem", False), (["exemplo.rem"], "exemplo.rem", False),
    (["--boleto", "boleto.rem"], "boleto.rem", True),
])
def test_sicoob_example_writes_remittance(tmp_path, args, filename, boleto):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicoob.py"), *args],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * 6
    assert records[0][163:166] == b"087"
    if boleto:
        assert records[1][:17] == b"75600011C2031040 "
        assert records[2][8:14] == b"00001J"
        assert records[3][8:19] == b"00002J 0052"
    else:
        assert records[1][:17] == b"75600011C2001045 "
        assert records[2][8:14] == b"00001A"
        assert records[3][8:14] == b"00002B"
