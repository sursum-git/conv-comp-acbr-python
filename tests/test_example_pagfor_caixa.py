import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("arguments,filename,form,segments", [
    ([], "pagamentos_caixa.rem", "01", ("A", "B")),
    (["saida.rem"], "saida.rem", "01", ("A", "B")),
    (["--boleto", "boleto.rem"], "boleto.rem", "31", ("J", "J")),
    (["--concessionaria", "agua.rem"], "agua.rem", "11", ("O",)),
    (["--fgts", "fgts.rem"], "fgts.rem", "11", ("O", "W")),
    (["--gps-impressao", "gps.rem"], "gps.rem", "17", ("N", "B")),
    (["--gare-sp", "gare-sp.rem"], "gare-sp.rem", "22", ("N",)),
    (["--ipva", "ipva.rem"], "ipva.rem", "25", ("N",)),
    (["--dpvat", "dpvat.rem"], "dpvat.rem", "27", ("N",)),
    (["--licenciamento", "licenciamento.rem"], "licenciamento.rem", "26", ("N",)),
    (["--darj-acbr", "darj.rem"], "darj.rem", "21", ("N",)),
    pytest.param(["--ordem-pagamento", "op.rem"], "op.rem", "10", ("A", "B"), id="ordem_pagamento"),
])
def test_caixa_example_writes_test_remittance(tmp_path, arguments, filename, form, segments):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_caixa.py"
    run = subprocess.run(
        [sys.executable, str(script), *arguments], cwd=tmp_path, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().decode("ascii").split("\r\n")
    assert end == ""
    assert [len(record) for record in records] == [240] * (4 + len(segments))
    assert all(record[:3] == "104" for record in records)
    assert [record[7] for record in records] == ["0", "1", *("3" for _ in segments), "5", "9"]
    assert records[0][40] == "T"
    assert records[1][9:16] == ("22" if form in ("11", "16", "17", "18", "21", "22", "23", "24", "25", "26", "27") else "20") + form + "041"
    assert tuple(line[13] for line in records[2:-2]) == segments
    if form == "10":
        assert records[2][17:20] == "700"
        assert records[2][92] == "0"
        assert records[3][210:225] == "FORNECEDOR-OP".ljust(15)
        assert records[3][225:] == " " * 15


def test_caixa_example_cancels_scheduled_pix_qr(tmp_path):
    """Detecta exemplo sem instrução de exclusão ou com total financeiro indevido."""
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_caixa.py"), "--cancelar-pix-qr", "pix.rem"],
        cwd=tmp_path, capture_output=True, env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    header, batch, j, j52, subtotal, trailer = (tmp_path / "pix.rem").read_bytes().decode("ascii").splitlines()
    assert all(len(record) == 240 for record in (header, batch, j, j52, subtotal, trailer))
    assert header[157:166] == "000002080" and header[171:174] == "PIX"
    assert batch[:17] == "10400011C2047041 "
    assert j[:17] == "1040001300001J999"
    assert j52[:19] == "1040001300002J   52" and j52[131:210].strip() == "pix.exemplo.com/cobv/abc123"
    assert subtotal[17:41] == "000004" + "0" * 18 and trailer[17:29] == "000001000006"
