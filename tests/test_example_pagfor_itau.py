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
    (["--gnre", "gnre.rem"], "gnre.rem", b"91030", b"O"),
    (["--gps", "gps.rem"], "gps.rem", b"17030", b"N"),
    (["--ipva", "ipva.rem"], "ipva.rem", b"25030", b"N"),
    (["--fgts", "fgts.rem"], "fgts.rem", b"35030", b"N"),
    (["--cartao-salario", "salario.rem"], "salario.rem", b"60040", b"A"),
    (["--ordem-pagamento", "op.rem"], "op.rem", b"10040", b"A"),
    (["--ted-ispb", "ted-ispb.rem"], "ted-ispb.rem", b"41040", b"AB"),
    (["--alterar-valor", "alterar-valor.rem"], "alterar-valor.rem", b"01040", b"A"),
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
    service = b"30" if form == b"60040" else b"22" if form[:2] in (b"17", b"25", b"35", b"91") else b"20"
    assert records[1][:17] == b"34100011C" + service + form + b" "
    assert b"".join(line[13:14] for line in records[2:-2]) == segments
    assert all(line[8:13] == b"00001" for line in records[2:-2])


def test_itau_example_changes_a_scheduled_amount(tmp_path):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_itau.py"), "--alterar-valor", "valor.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / "valor.rem").read_bytes().split(b"\r\n")
    assert end == b"" and [len(line) for line in records] == [240] * 5
    assert records[2][:17] == b"3410001300001A517"
    assert records[2][119:134] == b"000000000012550"
    assert records[3][17:] == b"000003" + b"0" * 36 + b" " * 181


def test_itau_example_generates_conventional_payroll(tmp_path):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_itau.py"), "--folha", "folha.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / "folha.rem").read_bytes().split(b"\r\n")
    assert end == b"" and [len(line) for line in records] == [240] * 5
    assert records[1][:17] == b"34100011C3001040 "
    assert records[2][13:14] == b"A"


def test_itau_example_faturas_generates_invoice_complement(tmp_path):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_itau.py"), "--faturas", "faturas.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / "faturas.rem").read_bytes().split(b"\r\n")
    assert end == b"" and [len(line) for line in records] == [240] * 7
    assert records[1][:17] == b"34100011C2001040 "
    assert b"".join(line[13:14] for line in records[2:-2]) == b"ABC"
    assert records[4][210:230] == b"FAT-42".ljust(20)
