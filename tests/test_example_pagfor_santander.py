import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,lot,segments", [
    ([], "pagamentos_santander.rem", b"2001031", b"AB"), (["exemplo.rem"], "exemplo.rem", b"2001031", b"AB"),
    (["--boleto", "titulos.rem"], "titulos.rem", b"2031030", b"JJ"),
    (["--pix", "qr.rem"], "qr.rem", b"2047031", b"JJ"),
    (["--pix-ispb", "pix-ispb.rem"], "pix-ispb.rem", b"2045031", b"AB"),
    (["--ted-conta-pagamento", "conta-pagamento.rem"], "conta-pagamento.rem", b"2303031", b"ABC"),
    (["--concessionaria", "contas.rem"], "contas.rem", b"2211030", b"O"),
    (["--fgts", "fgts.rem"], "fgts.rem", b"2211010", b"OW"),
    (["--gare-sp", "gare-sp.rem"], "gare-sp.rem", b"2222030", b"N"),
    (["--consulta-veicular", "consulta.rem"], "consulta.rem", b"1425010", b"N"),
    (["--dpvat-pr", "dpvat-pr.rem"], "dpvat-pr.rem", b"2227010", b"N"),
    (["--licenciamento-correios", "licenciamento.rem"], "licenciamento.rem", b"2226010", b"N"),
    (["--folha", "folha.rem"], "folha.rem", b"3001031", b"AB"),
])
def test_santander_example_writes_remittance(tmp_path, args, filename, lot, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_santander.py"), *args],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (4 + len(segments))
    assert records[0][163:166] == b"060"
    if args[:1] == ["--folha"]:
        assert records[0][163:171] == b"06000000"
    assert records[1][:17] == b"03300011C" + lot + b" "
    for sequence, record in enumerate(records[2:-2], start=1):
        assert record[8:13] == f"{sequence:05d}".encode("ascii")
    assert bytes(record[13] for record in records[2:-2]) == segments
    if args[:1] == ["--fgts"]:
        assert records[3][14:16] == b"19"
    if args[:1] == ["--consulta-veicular"]:
        assert records[2][95:110] == b"0" * 15
        assert records[-2][23:41] == b"0" * 18
    if args[:1] == ["--dpvat-pr"]:
        assert records[2][134:138] == b"2019" and records[2][147:149] == b"PR" and records[2][161:162] == b"4"
        assert records[2][95:110] == b"000000000005975"
    if args[:1] == ["--licenciamento-correios"]:
        assert records[2][95:110] == b"000000000007275" and records[2][161:163] == b"51"


def test_santander_example_writes_pix_b05_by_ispb(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "pix-ispb.rem"

    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_santander.py"), "--pix-ispb", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    _, _, detail_a, detail_b, *_ = output.read_bytes().splitlines()
    assert detail_a[17:23] == b"009000"
    assert detail_b[13:17] == b"B05 "
    assert detail_b[232:240] == b"01234567"
