import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,lot,segments", [
    ([], "pagamentos_santander.rem", b"2001031", b"AB"), (["exemplo.rem"], "exemplo.rem", b"2001031", b"AB"),
    (["--boleto", "titulos.rem"], "titulos.rem", b"2031030", b"JJ"),
    (["--pix", "qr.rem"], "qr.rem", b"2047031", b"JJ"),
    (["--ted-conta-pagamento", "conta-pagamento.rem"], "conta-pagamento.rem", b"2303031", b"ABC"),
    (["--concessionaria", "contas.rem"], "contas.rem", b"2211030", b"O"),
    (["--fgts", "fgts.rem"], "fgts.rem", b"2211010", b"OW"),
    (["--gare-sp", "gare-sp.rem"], "gare-sp.rem", b"2222030", b"N"),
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
