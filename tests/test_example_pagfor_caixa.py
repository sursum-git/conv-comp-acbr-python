import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("arguments,filename", [([], "pagamentos_caixa.rem"), (["saida.rem"], "saida.rem")])
def test_caixa_example_writes_test_remittance(tmp_path, arguments, filename):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_caixa.py"
    run = subprocess.run(
        [sys.executable, str(script), *arguments], cwd=tmp_path, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().decode("ascii").split("\r\n")
    assert end == ""
    assert [len(record) for record in records] == [240] * 6
    assert all(record[:3] == "104" for record in records)
    assert [record[7] for record in records] == ["0", "1", "3", "3", "5", "9"]
    assert records[0][40] == "T"
    assert records[1][9:16] == "2001041"
    assert (records[2][13], records[3][13]) == ("A", "B")
