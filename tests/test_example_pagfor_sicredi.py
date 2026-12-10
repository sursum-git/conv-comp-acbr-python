import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,service_form", [
    ([], "pagamentos_sicredi.rem", b"2001"), (["exemplo.rem"], "exemplo.rem", b"2001"),
    (["--boleto", "titulo.rem"], "titulo.rem", b"0331"), (["--pix", "qr.rem"], "qr.rem", b"0347"),
    (["--gps", "gps.rem"], "gps.rem", b"2217"),
    (["--concessionaria", "contas.rem"], "contas.rem", b"2211"),
    (["--darj-historico", "darj.rem"], "darj.rem", b"2221"),
])
def test_sicredi_example_writes_remittance(tmp_path, args, filename, service_form):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicredi.py"), *args], cwd=tmp_path,
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (5 if service_form.startswith(b"22") else 6)
    assert records[0][163:166] == b"082"
    assert records[1][:17] == b"74800011C" + service_form + b"042 "
    if service_form == b"2001":
        assert records[2][8:14] == b"00001A"
        assert records[3][8:14] == b"00002B"
    elif service_form == b"2211":
        assert records[2][8:18] == b"00001O0008"
    elif service_form.startswith(b"22"):
        assert records[2][8:17] == b"00001N000"
    else:
        assert records[2][8:17] == b"00001J000"
        assert records[3][8:19] == b"00002J 0152"
