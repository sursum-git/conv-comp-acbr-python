import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,batch,segments,count,debit", [
    ([], "pagamentos_cresol.rem", b"2001045", b"AB", 6, None),
    (["exemplo.rem"], "exemplo.rem", b"2001045", b"AB", 6, None),
    (["--boleto", "boleto.rem"], "boleto.rem", b"2031040", b"JJ", 6, None),
    (["--concessionaria", "conta.rem"], "conta.rem", b"2211012", b"O", 5, b"01"),
    (["--concessionaria", "--servico", "20", "--forma", "13", "--indicador-debito", "03", "conta_13.rem"],
     "conta_13.rem", b"2013000", b"O", 5, b"03"),
    (["--darj-acbr", "darj.rem"], "darj.rem", b"2221012", b"N", 5, b"01"),
])
def test_cresol_example_writes_remittance(tmp_path, args, filename, batch, segments, count, debit):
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
    assert [len(record) for record in records] == [240] * count
    assert records[0][163:166] == b"087"
    assert records[1][:17] == b"13300011C" + batch + b" "
    if debit is not None:
        assert records[1][222:224] == debit
    assert records[2][8:14] == b"00001" + segments[:1]
    if len(segments) == 2:
        assert records[3][8:14] == b"00002" + segments[1:]
