import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,form,segments", [
    ([], "pagamentos_itau.rem", b"01040", b"AB"),
    (["exemplo.rem"], "exemplo.rem", b"01040", b"AB"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"30030", b"JJ"),
    (["--pix", "pix.rem"], "pix.rem", b"47030", b"JJ"),
    (["--concessionaria", "agua.rem"], "agua.rem", b"13030", b"O"),
    (["--gps", "gps.rem"], "gps.rem", b"17030", b"N"),
    (["--ipva", "ipva.rem"], "ipva.rem", b"25030", b"N"),
    (["--fgts", "fgts.rem"], "fgts.rem", b"35030", b"N"),
])
def test_itau_example_generates_a_supplier_payment(tmp_path, args, filename, form, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_itau.py"), *args],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (4 + len(segments))
    assert records[0][:17] == b"34100000      081"
    service = b"22" if segments == b"N" else b"20"
    assert records[1][:17] == b"34100011C" + service + form + b" "
    assert b"".join(line[13:14] for line in records[2:-2]) == segments
    assert all(line[8:13] == b"00001" for line in records[2:-2])
