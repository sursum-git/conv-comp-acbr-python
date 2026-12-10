import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,filename,form,segments", [
    ([], "pagamentos_cecred.rem", b"01", b"AB"),
    (["exemplo.rem"], "exemplo.rem", b"01", b"AB"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"31", b"JJ"),
    (["--dda", "dda.rem"], "dda.rem", b"31", b"JJJ"),
])
def test_cecred_example_writes_remittance(tmp_path, args, filename, form, segments):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_cecred.py"), *args],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * (4 + len(segments))
    assert records[0][163:166] == b"088"
    assert records[1][:17] == b"08500011C20" + form + b"045 "
    assert b"".join(r[13:14] for r in records[2:-2]) == segments
    if "--dda" in args:
        assert records[4][13:19] == b"J 0053"
