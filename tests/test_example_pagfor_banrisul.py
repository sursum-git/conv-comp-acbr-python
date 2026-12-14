import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_banrisul_example_help_mentions_pix_qr():
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"), "--help"],
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    assert b"Pix QR" in run.stdout


@pytest.mark.parametrize("args,filename,form,segments", [
    ([], "pagamentos_banrisul.rem", b"01", (b"A", b"B")),
    (["exemplo.rem"], "exemplo.rem", b"01", (b"A", b"B")),
    (["--boleto", "boleto.rem"], "boleto.rem", b"31", (b"J", b"J")),
    (["--pix-qr", "pix.rem"], "pix.rem", b"47", (b"J", b"J")),
    (["--concessionaria", "conta.rem"], "conta.rem", b"11", (b"O",)),
])
def test_banrisul_example_writes_remittance(tmp_path, args, filename, form, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"), *args], cwd=tmp_path,
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(line) for line in records] == [240] * (4 + len(segments))
    assert records[0][163:166] == b"107"
    service = b"22" if form == b"11" else b"20"
    assert records[1][:17] == b"04100011C" + service + form + b"107 "
    for index, segment in enumerate(segments, start=1):
        assert records[index + 1][8:14] == f"{index:05}".encode() + segment
