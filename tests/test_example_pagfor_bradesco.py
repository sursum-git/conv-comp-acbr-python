import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("arguments,filename,segments,form", [
    ([], "pagamentos_bradesco.rem", b"AB", b"01"),
    (["minha_remessa_bradesco.rem"], "minha_remessa_bradesco.rem", b"AB", b"01"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"JJ", b"30"),
    (["--pix", "pix.rem"], "pix.rem", b"JJ", b"47"),
    (["--concessionaria", "agua.rem"], "agua.rem", b"O", b"11"),
    (["--fgts", "fgts.rem"], "fgts.rem", b"OW", b"11"),
    (["--gare-sp", "gare.rem"], "gare.rem", b"N", b"22"),
    (["--darf-simples", "simples.rem"], "simples.rem", b"N", b"18"),
    (["--ipva", "ipva.rem"], "ipva.rem", b"N", b"25"),
    (["--dpvat", "dpvat.rem"], "dpvat.rem", b"N", b"27"),
    (["--licenciamento", "licenciamento.rem"], "licenciamento.rem", b"N", b"26"),
    (["--op", "op.rem"], "op.rem", b"AB", b"10"),
    (["--retencoes", "retencoes.rem"], "retencoes.rem", b"ABC", b"01"),
])
def test_pagfor_bradesco_example_writes_cnab_240(tmp_path, arguments, filename, segments, form):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_bradesco.py"
    result = subprocess.run(
        [sys.executable, str(script), *arguments],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    content = (tmp_path / filename).read_bytes()
    assert content.isascii()
    *records, terminator = content.split(b"\r\n")
    assert terminator == b""
    assert [len(record) for record in records] == [240] * (len(segments) + 4)
    assert all(b"\r" not in record and b"\n" not in record for record in records)
    assert all(record[:3] == b"237" for record in records)
    assert b"".join(record[7:8] for record in records) == b"01" + b"3" * len(segments) + b"59"
    assert b"".join(record[13:14] for record in records[2:-2]) == segments
    assert records[1][11:13] == form


def test_pagfor_bradesco_example_writes_payroll_remittance(tmp_path):
    """Catches the example sending a salary employee through supplier C/20."""
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_bradesco.py"
    result = subprocess.run(
        [sys.executable, str(script), "--folha", "folha.rem"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    content = (tmp_path / "folha.rem").read_bytes()
    *records, terminator = content.split(b"\r\n")
    assert terminator == b""
    assert [len(record) for record in records] == [240] * 6
    assert records[1][:17] == b"23700011C3001045 "
    assert b"".join(record[13:14] for record in records[2:-2]) == b"AB"
