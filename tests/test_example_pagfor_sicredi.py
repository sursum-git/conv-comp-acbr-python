import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,service_form,file_layout,batch_layout", [
    ([], "pagamentos_sicredi.rem", b"2001", b"082", b"042"),
    (["exemplo.rem"], "exemplo.rem", b"2001", b"082", b"042"),
    (["--folha", "folha.rem"], "folha.rem", b"3001", b"082", b"042"),
    (["--boleto", "titulo.rem"], "titulo.rem", b"0331", b"082", b"042"),
    (["--pix", "qr.rem"], "qr.rem", b"0347", b"082", b"042"),
    (["--ted-ispb", "ted-ispb.rem"], "ted-ispb.rem", b"2041", b"089", b"045"),
    (["--gps", "gps.rem"], "gps.rem", b"2217", b"082", b"042"),
    (["--gps", "--leiaute-atual", "gps-atual.rem"], "gps-atual.rem", b"2217", b"089", b"012"),
    (["--concessionaria", "contas.rem"], "contas.rem", b"2211", b"082", b"042"),
    (["--concessionaria", "--leiaute-atual", "contas-atual.rem"], "contas-atual.rem", b"2211", b"089", b"012"),
    (["--darj-historico", "darj.rem"], "darj.rem", b"2221", b"082", b"042"),
])
def test_sicredi_example_writes_remittance(tmp_path, args, filename, service_form, file_layout, batch_layout):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicredi.py"), *args], cwd=tmp_path,
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (5 if service_form.startswith(b"22") else 6)
    assert records[0][163:166] == file_layout
    assert records[1][:17] == b"74800011C" + service_form + batch_layout + b" "
    if service_form in (b"2001", b"2041", b"3001"):
        assert records[2][8:14] == b"00001A"
        assert records[3][8:14] == b"00002B"
    elif service_form == b"2211":
        assert records[2][8:18] == b"00001O0008"
    elif service_form.startswith(b"22"):
        assert records[2][8:17] == b"00001N000"
    else:
        assert records[2][8:17] == b"00001J000"
        assert records[3][8:19] == b"00002J 0152"


def test_sicredi_example_writes_ted_by_ispb(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "ted-ispb.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_sicredi.py"), "--ted-ispb", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    _, _, detail_a, detail_b, *_ = output.read_bytes().splitlines()
    assert detail_a[17:20] == b"888"
    assert detail_b[232:240] == b"01234567"
