import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("arguments,filename,form,segments", [
    ([], "pagamentos_caixa.rem", "01", ("A", "B")),
    (["saida.rem"], "saida.rem", "01", ("A", "B")),
    (["--boleto", "boleto.rem"], "boleto.rem", "31", ("J", "J")),
])
def test_caixa_example_writes_test_remittance(tmp_path, arguments, filename, form, segments):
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
    assert records[1][9:16] == "20" + form + "041"
    assert (records[2][13], records[3][13]) == segments
