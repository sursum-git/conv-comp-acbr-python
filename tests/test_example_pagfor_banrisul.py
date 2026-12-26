import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_banrisul_example_help_mentions_pix_modes_and_order_payment():
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"), "--help"],
        capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    assert b"Pix B05" in run.stdout
    assert b"Pix QR" in run.stdout
    assert b"Ordem de Pagamento" in run.stdout


@pytest.mark.parametrize("args,filename,service,form,version,segments", [
    ([], "pagamentos_banrisul.rem", b"20", b"01", b"107", (b"A", b"B")),
    (["exemplo.rem"], "exemplo.rem", b"20", b"01", b"107", (b"A", b"B")),
    (["--boleto", "boleto.rem"], "boleto.rem", b"20", b"31", b"107", (b"J", b"J")),
    (["--pix-ispb", "pix-ispb.rem"], "pix-ispb.rem", b"20", b"45", b"107", (b"A", b"B")),
    (["--pix-qr", "pix.rem"], "pix.rem", b"20", b"47", b"107", (b"J", b"J")),
    (["--op", "op.rem"], "op.rem", b"20", b"10", b"107", (b"A", b"B")),
    (["--concessionaria", "conta.rem"], "conta.rem", b"22", b"11", b"107", (b"O",)),
    (["--gps", "gps.rem"], "gps.rem", b"22", b"17", b"012", (b"N",)),
    (["--darf", "darf.rem"], "darf.rem", b"22", b"16", b"012", (b"N",)),
    (["--darf-simples", "das.rem"], "das.rem", b"22", b"18", b"012", (b"N",)),
])
def test_banrisul_example_writes_remittance(tmp_path, args, filename, service, form, version, segments):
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
    assert records[1][:17] == b"04100011C" + service + form + version + b" "
    for index, segment in enumerate(segments, start=1):
        assert records[index + 1][8:14] == f"{index:05}".encode() + segment


def test_banrisul_example_writes_pix_b05_by_ispb(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "pix-ispb.rem"

    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"), "--pix-ispb", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    _, _, detail_a, detail_b, *_ = output.read_bytes().splitlines()
    assert detail_a[17:23] == b"888341"
    assert detail_b[13:17] == b"B05 "
    assert detail_b[232:240] == b"01234567"


def test_banrisul_example_cancels_a_concession(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "exclusao.rem"

    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"),
         "--cancelar-concessionaria", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    header, batch, detail, subtotal, trailer = output.read_bytes().splitlines()
    assert header[157:166] == b"000002107"
    assert batch[:17] == b"04100011C2211107 "
    assert detail[:17] == b"0410001300001O999"
    assert detail[142:162] == b"NOSSO-100".ljust(20)
    assert subtotal[17:41] == b"000003000000000000001995"
    assert trailer[17:29] == b"000001000005"


def test_banrisul_example_cancels_a_transfer(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "exclusao-transferencia.rem"

    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"),
         "--cancelar-transferencia", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )

    assert run.returncode == 0, run.stderr.decode(errors="replace")
    header, batch, a, b, subtotal, trailer = output.read_bytes().splitlines()
    assert header[157:166] == b"000002107"
    assert batch[:17] == b"04100011C2001107 "
    assert a[:17] == b"0410001300001A999"
    assert b[:17] == b"0410001300002B   "
    assert subtotal[17:41] == b"000004000000000000001995"
    assert trailer[17:29] == b"000001000006"


def test_banrisul_example_cancels_a_boleto(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "exclusao-boleto.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"),
         "--cancelar-boleto", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    header, batch, j, j52, subtotal, trailer = output.read_bytes().splitlines()
    assert header[157:166] == b"000002107"
    assert batch[:17] == b"04100011C2031107 "
    assert j[:17] == b"0410001300001J999" and j52[13:19] == b"J 0152"
    assert subtotal[17:41] == b"000004000000000000001995"
    assert trailer[17:29] == b"000001000006"


def test_banrisul_example_writes_pix_payment_institution(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "pix-instituicao.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_banrisul.py"),
         "--pix-conta-pagamento", str(output)],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    _, batch, a, b, c, subtotal, trailer = output.read_bytes().splitlines()
    assert batch[:17] == b"04100011C2345107 "
    assert (a[13:14], b[13:17], c[13:14]) == (b"A", b"B05 ", b"C")
    assert c[127:147] == b"12345678901234567890"
    assert subtotal[17:41] == b"000005000000000000001995"
    assert trailer[17:29] == b"000001000007"
